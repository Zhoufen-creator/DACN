"""Chấm điểm và ra quyết định cho giao dịch ULB (gói v2), dùng chung cho notebook và API.

Gói v2 lưu tại models/ULB/fraud_package_v2.joblib.

Luồng: XGBoost -> điểm thô -> logit; Autoencoder (chỉ học giao dịch hợp lệ) -> 3 đặc trưng độ lạ
(ae_mse, ae_max, ae_lat, đều lấy log); hồi quy logistic gộp 4 đặc trưng thành xác suất p;
bộ quyết định 3 mức theo chi phí (APPROVE / REVIEW / BLOCK).

Ví dụ:
    from module.ULB.fraud_scorer import FraudScorer
    scorer = FraudScorer("models/ULB/fraud_package_v2.joblib")
    result = scorer.score(df)    # DataFrame hoặc dict
"""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ACTIONS = np.array(["APPROVE", "REVIEW", "BLOCK"])   # 0, 1, 2
AE_FEATURES = ["ae_mse", "ae_max", "ae_lat"]
_ACT = {"relu": lambda x: np.maximum(x, 0.0), "tanh": np.tanh,
        "logistic": lambda x: 1.0 / (1.0 + np.exp(-x)), "identity": lambda x: x}


def to_logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def safe_log(x):
    return np.log(np.maximum(np.asarray(x, dtype=float), 1e-12))


def platt_transform(raw, coef, intercept):
    """Đổi điểm thô của XGBoost thành xác suất đã hiệu chuẩn (Platt scaling)."""
    z = coef * to_logit(raw) + intercept
    return 1.0 / (1.0 + np.exp(-z))


def decide_3tier(p, amount, review_cost, block_cost, analyst_recall=1.0):
    """Chọn hành động có chi phí kỳ vọng thấp nhất.
    Approve = p x Amount; Block = (1 - p) x chi phí chặn nhầm; Review = chi phí điều tra.
    Trả về (mảng hành động 0/1/2, lợi ích kỳ vọng của review so với lựa chọn tốt nhất còn lại)."""
    p, amount = np.asarray(p, dtype=float), np.asarray(amount, dtype=float)
    c_app = p * amount
    c_blk = (1 - p) * block_cost
    c_rev = review_cost + (1 - analyst_recall) * p * amount
    d = np.where(c_app <= c_blk, 0, 2)
    benefit = np.minimum(c_app, c_blk) - c_rev
    d[benefit > 0] = 1
    return d, benefit


# ---------------------------------------------------------------------------
# Autoencoder
# ---------------------------------------------------------------------------
def ae_preprocess(X, scaler, amount_idx, log_amount=True):
    """Đầu vào Autoencoder: log(1 + Amount), rồi chuẩn hóa bằng bộ chuẩn hóa học trên train."""
    Z = np.array(X, dtype=float, copy=True)
    if log_amount:
        Z[:, amount_idx] = np.log1p(Z[:, amount_idx])
    return scaler.transform(Z)


def ae_score(ae, Z):
    """Sai số bình phương trung bình khi Autoencoder vẽ lại giao dịch (điểm của v1, chưa lấy log)."""
    return ((ae.predict(Z) - Z) ** 2).mean(axis=1)


def ae_forward(ae, Z):
    """Chạy MLPRegressor từng tầng (kết quả giống ae.predict), và trả về thêm mã nén ở tầng ẩn hẹp nhất.
    Trả về (mã nén, bản vẽ lại)."""
    hidden = np.atleast_1d(ae.hidden_layer_sizes)
    k = int(np.argmin(hidden))                  # vị trí tầng hẹp nhất trong các tầng ẩn
    f, f_out = _ACT[ae.activation], _ACT[ae.out_activation_]
    h, code, n = np.asarray(Z, dtype=float), None, len(ae.coefs_)
    for i, (W, b) in enumerate(zip(ae.coefs_, ae.intercepts_)):
        h = h @ W + b
        h = f(h) if i < n - 1 else f_out(h)
        if i == k:
            code = h
    return code, h


def fit_gaussian(M):
    """Trung bình và ma trận nghịch đảo hiệp phương sai (bỏ các hướng gần như không đổi)."""
    M = np.asarray(M, dtype=float)
    mean = M.mean(axis=0)
    w, V = np.linalg.eigh(np.cov(M, rowvar=False))
    keep = w > 1e-6 * w.max()
    prec = (V[:, keep] / w[keep]) @ V[:, keep].T
    return mean, prec


def mahalanobis_sq(M, mean, prec):
    D = np.asarray(M, dtype=float) - mean
    return np.einsum("ij,jk,ik->i", D, prec, D)


def ae_features(ae, Z, lat_mean, lat_prec):
    """3 đặc trưng độ lạ, đều lấy log vì đuôi rất dài."""
    code, recon = ae_forward(ae, Z)
    err = (recon - Z) ** 2
    return {"ae_mse": safe_log(err.mean(axis=1)),
            "ae_max": safe_log(err.max(axis=1)),
            "ae_lat": safe_log(mahalanobis_sq(code, lat_mean, lat_prec))}


def lr_input(raw_xgb, feats, lr_features):
    """Ghép đầu vào cho hồi quy logistic theo đúng thứ tự cột đã học."""
    cols = {"xgb_logit": to_logit(raw_xgb), **feats}
    return np.column_stack([cols[c] for c in lr_features])


# ---------------------------------------------------------------------------
# v1 (đã ngừng dùng)
# ---------------------------------------------------------------------------
def apply_safety_net(decision, amount, s, s_threshold, amount_threshold):
    """Lưới an toàn của v1: Approve + số tiền lớn + điểm bất thường cao thì đổi sang Review."""
    flip = (decision == 0) & (np.asarray(amount) >= amount_threshold) & (np.asarray(s) >= s_threshold)
    out = decision.copy()
    out[flip] = 1
    return out, flip


# ---------------------------------------------------------------------------
# Chấm điểm cho API
# ---------------------------------------------------------------------------
class FraudScorer:
    """Nạp gói v2 một lần, sau đó chấm điểm từng giao dịch hoặc theo lô."""

    def __init__(self, package_path):
        self.pkg = joblib.load(Path(package_path))
        if self.pkg.get("version") != 2:
            raise ValueError("Gói này không phải v2 (cần models/ULB/fraud_package_v2.joblib)")
        self.features = list(self.pkg["features"])
        self.amount_idx = self.features.index(self.pkg["amount_col"])

    @property
    def scenarios(self):
        return self.pkg["scenarios"]

    def _to_matrix(self, records):
        df = pd.DataFrame([records]) if isinstance(records, dict) else pd.DataFrame(records)
        missing = [c for c in self.features if c not in df.columns]
        if missing:
            raise ValueError(f"Thiếu {len(missing)} cột đầu vào: {missing}")
        X = df[self.features].apply(pd.to_numeric, errors="raise").to_numpy(dtype=float)
        if not np.isfinite(X).all():
            raise ValueError("Có giá trị rỗng hoặc không phải số trong đầu vào")
        if (X[:, self.amount_idx] < 0).any():
            raise ValueError("Amount không được âm")
        return X

    def score(self, records, scenario=None, review_cost=None, block_cost=None, model="v2"):
        """records: dict (1 giao dịch), list các dict hoặc DataFrame có đủ 29 cột (V1..V28, Amount).
        scenario: khóa kịch bản chi phí trong gói; hoặc truyền review_cost và block_cost.
        model: "v2" (hồi quy logistic) hoặc "xgb" (chỉ XGBoost + Platt, để đối chiếu)."""
        if model not in ("v2", "xgb"):
            raise ValueError('model phải là "v2" hoặc "xgb"')
        pkg = self.pkg
        X = self._to_matrix(records)
        if review_cost is None or block_cost is None:
            sc = pkg["scenarios"][scenario or pkg["default_scenario"]]
            review_cost, block_cost = sc["review"], sc["block"]
        amount = X[:, self.amount_idx]

        raw = pkg["xgb"].predict_proba(X)[:, 1]
        p_xgb = platt_transform(raw, pkg["platt"]["coef"], pkg["platt"]["intercept"])
        Z = ae_preprocess(X, pkg["ae_scaler"], self.amount_idx, pkg["ae_log_amount"])
        feats = ae_features(pkg["ae"], Z, pkg["ae_lat_mean"], pkg["ae_lat_prec"])
        p_v2 = pkg["lr"].predict_proba(lr_input(raw, feats, pkg["lr_features"]))[:, 1]

        p = p_v2 if model == "v2" else p_xgb
        d, benefit = decide_3tier(p, amount, review_cost, block_cost, pkg["analyst_recall"])
        return pd.DataFrame({
            "p_fraud": p,
            "decision": ACTIONS[d],
            "review_priority": benefit,
            "p_xgb": p_xgb,
            **feats,
            "flag_f1": raw >= pkg["f1_threshold"],
            "score_raw": raw,
        })
