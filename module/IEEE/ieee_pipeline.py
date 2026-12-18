"""Pipeline IEEE-CIS: đọc dữ liệu, tạo đặc trưng, tiền xử lý cho Autoencoder và chấm điểm cho API.

Dữ liệu: dataset/IEEE/ (train_transaction.csv, train_identity.csv từ Kaggle ieee-fraud-detection).
Không dùng file test của Kaggle vì nhãn của nó không công khai.

Đặc trưng lịch sử thẻ: uid = card1 + addr1 + ngày mở thẻ (TransactionDT / 86400 - D1). Mỗi giao dịch chỉ dùng
các giao dịch TRƯỚC ĐÓ của cùng uid (không dùng nhãn), nên dùng được khi triển khai.

Ví dụ:
    from module.IEEE.ieee_pipeline import IEEEFraudScorer
    scorer = IEEEFraudScorer("models/IEEE/ieee_package.joblib")
    result = scorer.score(new_transactions, history=past_transactions)
"""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.preprocessing import QuantileTransformer

from module.ULB.fraud_scorer import ACTIONS, ae_features, decide_3tier, lr_input, platt_transform

ID_COL, TARGET, TIME_COL, AMOUNT_COL = "TransactionID", "isFraud", "TransactionDT", "TransactionAmt"
HISTORY_KEYS = ["card1", "addr1", "D1"]
HISTORY_FEATURES = ["uid_cnt_prev", "uid_cnt_24h", "uid_dt_prev", "uid_amt_mean_prev", "uid_amt_ratio", "card1_cnt_prev"]
TIME_FEATURES = ["hour", "dow"]
ID_LIKE = ["card1", "card2", "card3", "card5", "addr1", "addr2"]   # mã định danh dạng số: XGBoost dùng, Autoencoder không dùng
DAY = 86400
D_NORM_COLS = [f"D{i}" for i in range(1, 16) if i != 9]   # bỏ D9 (giờ trong ngày): chuẩn hóa sẽ thành ngày tuyệt đối
# Đặc trưng bổ sung (chỉ XGBoost dùng): cột D tính lại theo ngày giao dịch, email người mua và người nhận có trùng không,
# phần lẻ của số tiền, số ô trống trong dòng
EXTRA_FEATURES = [f"{c}_norm" for c in D_NORM_COLS] + ["email_match", "amt_cents", "n_missing"]


# ---------------------------------------------------------------------------
# Đọc dữ liệu
# ---------------------------------------------------------------------------
def load_raw(data_dir):
    """Đọc và ghép hai bảng (left join theo TransactionID), giảm float64 -> float32, sắp theo thời gian."""
    data_dir = Path(data_dir)
    tr = pd.read_csv(data_dir / "train_transaction.csv", low_memory=False)
    tr = _downcast(tr)
    idn = pd.read_csv(data_dir / "train_identity.csv", low_memory=False)
    idn.columns = [c.replace("-", "_") for c in idn.columns]       # file test của Kaggle dùng "id-01", file train dùng "id_01"
    df = tr.merge(_downcast(idn), on=ID_COL, how="left")
    del tr, idn
    return df.sort_values([TIME_COL, ID_COL], kind="stable").reset_index(drop=True)


def _downcast(df):
    for c in df.columns:
        if c in (ID_COL, TIME_COL, TARGET):
            continue
        if df[c].dtype == "float64" or df[c].dtype == "int64":
            df[c] = df[c].astype("float32")
    return df


def split_time_idx(n, train_frac=0.6, val_frac=0.2):
    """Chia theo thời gian (dữ liệu đã sắp xếp): trả về 3 mảng chỉ số train, validation, test."""
    i, j = int(n * train_frac), int(n * (train_frac + val_frac))
    return np.arange(0, i), np.arange(i, j), np.arange(j, n)


# ---------------------------------------------------------------------------
# Đặc trưng
# ---------------------------------------------------------------------------
def categorical_columns(df):
    return [c for c in df.columns if df[c].dtype == object or str(df[c].dtype) in ("string", "str", "category")]


def fit_cat_maps(train_df, cat_cols):
    """Mã hóa cột phân loại: giá trị -> số, xếp theo tần suất trên train. Giá trị lạ hoặc trống -> NaN."""
    return {c: {v: float(k) for k, v in enumerate(train_df[c].value_counts().index)} for c in cat_cols}


def apply_cat_maps(df, cat_maps):
    out = {}
    for c, m in cat_maps.items():
        s = df[c] if c in df.columns else pd.Series(np.nan, index=df.index)
        out[c] = s.map(m).astype("float32")
    return pd.DataFrame(out, index=df.index)


def time_features(dt):
    dt = np.asarray(dt, dtype=np.int64)
    return pd.DataFrame({"hour": ((dt // 3600) % 24).astype("float32"), "dow": ((dt // DAY) % 7).astype("float32")})


def history_features(df):
    """Đặc trưng lịch sử thẻ, chỉ dùng giao dịch đứng TRƯỚC trong df (df phải sắp theo thời gian).
    Hàng thiếu card1/addr1/D1 thì để trống (NaN)."""
    n = len(df)
    pos = np.arange(n)
    dt = df[TIME_COL].to_numpy(np.int64)
    amt = df[AMOUNT_COL].to_numpy(np.float64)
    card1, addr1, d1 = (df[c].to_numpy(np.float64) for c in HISTORY_KEYS)
    start_day = np.round(np.floor(dt / DAY) - d1)                        # ngày mở thẻ (ước lượng)
    ok = ~(np.isnan(card1) | np.isnan(addr1) | np.isnan(start_day))
    keys = pd.DataFrame({"card1": card1, "addr1": addr1, "start": start_day})
    code = keys.groupby(["card1", "addr1", "start"], sort=False, dropna=False).ngroup().to_numpy()
    code = np.where(ok, code, -1)                                        # -1: thiếu khóa, không tính theo uid
    out = pd.DataFrame(index=df.index, columns=HISTORY_FEATURES, dtype="float32")

    m = code >= 0
    if m.any():
        idx = pos[m]
        order = np.lexsort((idx, dt[m], code[m]))                         # theo (uid, thời gian, thứ tự gốc)
        s_idx, s_code, s_dt, s_amt = idx[order], code[m][order], dt[m][order], amt[m][order]
        first = np.r_[True, s_code[1:] != s_code[:-1]]
        grp_start = np.maximum.accumulate(np.where(first, np.arange(len(s_idx)), 0))
        cnt_prev = np.arange(len(s_idx)) - grp_start
        csum = np.cumsum(s_amt)
        sum_prev = csum - s_amt - np.where(grp_start > 0, csum[grp_start - 1], 0.0)
        mean_prev = np.where(cnt_prev > 0, sum_prev / np.maximum(cnt_prev, 1), np.nan)
        dt_prev = np.where(first, np.nan, s_dt - np.r_[s_dt[0], s_dt[:-1]])
        key = s_code.astype(np.int64) * np.int64(10**9) + s_dt            # khoảng cách giữa 2 uid >> 1 ngày
        cnt_24h = np.arange(len(s_idx)) - np.searchsorted(key, key - DAY, side="left")
        cnt_24h = np.minimum(cnt_24h, cnt_prev)
        vals = {"uid_cnt_prev": cnt_prev, "uid_cnt_24h": cnt_24h, "uid_dt_prev": dt_prev,
                "uid_amt_mean_prev": mean_prev, "uid_amt_ratio": s_amt / mean_prev}
        for c, v in vals.items():
            col = np.full(n, np.nan, dtype=np.float32)
            col[s_idx] = v
            out[c] = col

    c1 = pd.Series(card1)
    cc = c1.groupby(c1, sort=False, dropna=False).cumcount().to_numpy()
    out["card1_cnt_prev"] = np.where(np.isnan(card1), np.nan, cc).astype("float32")
    return out.astype("float32")


def extra_features(raw, base):
    """Đặc trưng bổ sung, chỉ dùng chính dòng đó (không cần lịch sử, không dùng nhãn).
    base: cột số và cột phân loại đã mã hóa của cùng các dòng (để đếm ô trống)."""
    day = np.floor(raw[TIME_COL].to_numpy(np.int64) / DAY)
    out = {}
    for c in D_NORM_COLS:
        col = raw[c].to_numpy(np.float64) if c in raw.columns else np.full(len(raw), np.nan)
        out[f"{c}_norm"] = col - day
    p_mail = raw["P_emaildomain"] if "P_emaildomain" in raw.columns else pd.Series(np.nan, index=raw.index)
    r_mail = raw["R_emaildomain"] if "R_emaildomain" in raw.columns else pd.Series(np.nan, index=raw.index)
    both = (p_mail.notna() & r_mail.notna()).to_numpy()
    out["email_match"] = np.where(both, (p_mail.astype(object) == r_mail.astype(object)).to_numpy(), np.nan)
    out["amt_cents"] = raw[AMOUNT_COL].to_numpy(np.float64) % 1
    out["n_missing"] = base.isna().sum(axis=1).to_numpy(np.float64)
    return pd.DataFrame(out).astype("float32")[EXTRA_FEATURES]


def build_features(raw, cat_maps, hist=None):
    """Bảng đặc trưng cho mô hình: cột gốc (trừ ID, nhãn, thời gian), cột phân loại đã mã hóa, giờ/thứ, lịch sử thẻ,
    đặc trưng bổ sung. raw phải theo thứ tự thời gian nếu hist=None (khi đó lịch sử tính ngay trên raw)."""
    drop = {ID_COL, TARGET, TIME_COL, *cat_maps}
    num_cols = [c for c in raw.columns if c not in drop and not c.startswith("_")]
    base = pd.concat([raw[num_cols].astype("float32").reset_index(drop=True),
                      apply_cat_maps(raw, cat_maps).reset_index(drop=True)], axis=1)
    parts = [base,
             time_features(raw[TIME_COL]).reset_index(drop=True),
             (history_features(raw) if hist is None else hist).reset_index(drop=True),
             extra_features(raw.reset_index(drop=True), base)]
    return pd.concat(parts, axis=1)


# ---------------------------------------------------------------------------
# Tiền xử lý cho Autoencoder
# ---------------------------------------------------------------------------
def select_ae_columns(feats_legit_train, cat_cols, max_missing=0.5):
    """Cột số (không phân loại, không mã định danh, không giờ/thứ, không đặc trưng bổ sung), trống không quá max_missing,
    không hằng số."""
    skip = set(cat_cols) | set(ID_LIKE) | set(TIME_FEATURES) | set(EXTRA_FEATURES)
    cols = []
    for c in feats_legit_train.columns:
        if c in skip:
            continue
        s = feats_legit_train[c]
        if s.isna().mean() <= max_missing and s.nunique(dropna=True) > 1:
            cols.append(c)
    return cols


def fit_ae_transformer(X_legit, seed=42, n_quantiles=1000, subsample=200_000):
    """Đưa mỗi cột về phân phối chuẩn theo phân vị. Ô trống giữ NaN khi học."""
    X_legit = np.asarray(X_legit, dtype=np.float64)
    return QuantileTransformer(output_distribution="normal", n_quantiles=min(n_quantiles, len(X_legit)),
                               subsample=subsample, random_state=seed).fit(X_legit)


_BOUNDS = 1e-7   # giống sklearn (BOUNDS_THRESHOLD)


def ae_transform(qt, X):
    """Giống qt.transform nhưng nhanh hơn khi chấm từng giao dịch. Ô trống điền 0 (trung vị sau biến đổi)."""
    X = np.asarray(X, dtype=np.float64)
    q, ref = qt.quantiles_, qt.references_
    U = np.full(X.shape, np.nan)
    for j in range(X.shape[1]):
        col, qj = X[:, j], q[:, j]
        fin = ~np.isnan(col)
        x = col[fin]
        u = np.full(len(col), np.nan)
        u[fin] = 0.5 * (np.interp(x, qj, ref) - np.interp(-x, -qj[::-1], -ref[::-1]))
        u[col == qj[-1]] = 1.0
        u[col == qj[0]] = 0.0
        U[:, j] = u
    Z = np.clip(norm.ppf(U), norm.ppf(_BOUNDS - np.spacing(1)), norm.ppf(1 - (_BOUNDS - np.spacing(1))))
    return np.nan_to_num(Z, nan=0.0)


# ---------------------------------------------------------------------------
# Chấm điểm cho API
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Chi phí cho quyết định 3 mức (nguồn: Chi_phi_3_muc_can_cu.md)
# ---------------------------------------------------------------------------
WAGE_PER_HOUR = 36.92      # BLS, trung vị 5/2024, nhóm Claims adjusters, examiners, and investigators
REVIEW_MINUTES = {"Thấp": 5.6, "Vừa": 10.0, "Cao": 15.0}   # MRC (qua Ravelin) / Forter 5–10 phút / MRC 2014 (qua Riskified)
GROSS_MARGIN = 0.33        # Damodaran 1/2026, Retail (General): biên lợi nhuận gộp mất khi chặn nhầm
CHURN_Q = 0.27             # Signifyd: 27% khách không quay lại sau khi bị chặn nhầm
FUTURE_DAYS = 30           # cửa sổ tính chi tiêu sau này của cùng thẻ
DEFAULT_SCENARIO = "Vừa"


def future_legit_spend(feats, dt, amount, y, window_days=FUTURE_DAYS):
    """Tổng tiền giao dịch HỢP LỆ của cùng uid trong window_days ngày sau mỗi giao dịch (không tính chính nó).
    uid = card1 + addr1 + ngày mở thẻ, giống đặc trưng lịch sử. Thiếu khóa thì NaN."""
    card1, addr1, d1 = (feats[c].to_numpy(np.float64) for c in HISTORY_KEYS)
    start = np.round(np.floor(dt / DAY) - d1)
    ok = ~(np.isnan(card1) | np.isnan(addr1) | np.isnan(start))
    code = pd.DataFrame({"a": card1, "b": addr1, "c": start}).groupby(["a", "b", "c"], sort=False, dropna=False).ngroup().to_numpy()
    out = np.full(len(dt), np.nan)
    idx = np.flatnonzero(ok)
    s_idx = idx[np.lexsort((idx, dt[idx], code[idx]))]           # theo (uid, thời gian, thứ tự gốc)
    key = code[s_idx].astype(np.int64) * np.int64(10**9) + dt[s_idx]
    csum = np.cumsum(np.where(y[s_idx] == 0, amount[s_idx], 0.0))
    end = np.searchsorted(key, key + window_days * DAY, side="right") - 1
    out[s_idx] = csum[end] - csum
    return out


def estimate_s_bar(feats, dt, amount, y, train_idx, window_days=FUTURE_DAYS):
    """S̄: chi tiêu hợp lệ trung bình trong window_days ngày sau của cùng thẻ, ước lượng trên train
    (chỉ giao dịch hợp lệ, có đủ khóa uid và đủ window_days ngày quan sát)."""
    S = future_legit_spend(feats, dt, amount, y, window_days)
    tr = np.asarray(train_idx)
    est = tr[(y[tr] == 0) & ~np.isnan(S[tr]) & (dt[tr] + window_days * DAY <= dt[tr].max())]
    return float(S[est].mean()), int(len(est))


def cost_scenarios(s_bar):
    """3 mức chi phí theo số liệu thực tế. Chặn nhầm tính theo từng giao dịch: g x (Amount + q x S̄)."""
    return {name: {"label": f"{name} (kiểm tra {m:g} phút)", "review": round(m / 60 * WAGE_PER_HOUR, 2),
                   "block": None, "margin": GROSS_MARGIN, "churn": CHURN_Q, "s_bar": round(float(s_bar), 2)}
            for name, m in REVIEW_MINUTES.items()}


def scenario_block_cost(scenario, amount):
    """Chi phí chặn nhầm của kịch bản: hằng số nếu scenario["block"] có giá trị, ngược lại g x (Amount + q x S̄)."""
    if scenario.get("block") is not None:
        return scenario["block"]
    amount = np.asarray(amount, dtype=float)
    return scenario["margin"] * (amount + scenario["churn"] * scenario["s_bar"])


class IEEEFraudScorer:
    """Nạp gói IEEE-CIS một lần, rồi chấm điểm giao dịch mới.

    history: giao dịch trước đó (DataFrame có TransactionDT, TransactionAmt, card1, addr1, D1). Chỉ dòng cùng card1
    với giao dịch mới được dùng. Thiếu history thì coi là giao dịch đầu tiên của thẻ."""

    def __init__(self, package_path):
        self.pkg = joblib.load(Path(package_path))
        if self.pkg.get("version") != "ieee-1":
            raise ValueError("Gói này không phải gói IEEE-CIS. Chạy src/IEEE/eval/eval.ipynb để tạo models/IEEE/ieee_package.joblib")

    @property
    def scenarios(self):
        return self.pkg["scenarios"]

    def _frame(self, records):
        df = pd.DataFrame([records]) if isinstance(records, dict) else pd.DataFrame(records)
        miss = [c for c in (TIME_COL, AMOUNT_COL) if c not in df.columns]
        if miss:
            raise ValueError(f"Thiếu cột bắt buộc: {miss}")
        if df[[TIME_COL, AMOUNT_COL]].isna().any().any():
            raise ValueError("TransactionDT và TransactionAmt không được trống")
        cats = list(self.pkg["cat_maps"])
        nums = [c for c in self.pkg["raw_columns"] if c not in self.pkg["cat_maps"]]
        df = df.reindex(columns=[TIME_COL, *nums, *cats])               # cột không có thì coi là trống (dữ liệu gốc vốn rất thưa)
        out = pd.concat([df[[TIME_COL]].astype(np.int64), df[nums].astype(np.float32), df[cats]], axis=1)
        if (out[AMOUNT_COL] < 0).any():
            raise ValueError("TransactionAmt không được âm")
        return out

    def _history(self, new, history):
        cols = [TIME_COL, AMOUNT_COL, *HISTORY_KEYS]
        new_h = new[cols].assign(_new=True, _order=np.arange(len(new)))
        if history is not None and len(history):
            h = pd.DataFrame(history)
            h = h[h["card1"].isin(new["card1"].dropna().unique())][cols]
            h = h.assign(_new=False, _order=-1).astype({c: "float64" for c in [AMOUNT_COL, *HISTORY_KEYS]})
            both = pd.concat([h, new_h], ignore_index=True)
        else:
            both = new_h.reset_index(drop=True)
        both[TIME_COL] = both[TIME_COL].astype(np.int64)
        both = both.sort_values(TIME_COL, kind="stable").reset_index(drop=True)   # lịch sử đứng trước khi trùng thời điểm
        hf = history_features(both)
        sel = both["_new"].to_numpy()
        return hf[sel].set_axis(both.loc[sel, "_order"].to_numpy()).sort_index().reset_index(drop=True)

    def score(self, records, history=None, scenario=None, review_cost=None, block_cost=None, model="v2"):
        """records: dict hoặc DataFrame các giao dịch mới (cột gốc của IEEE-CIS; thiếu cột nào coi là trống).
        model: "v2" (hồi quy logistic gộp XGBoost + Autoencoder) hoặc "xgb" (chỉ XGBoost + Platt).
        scenario: tên mức chi phí trong gói ("Thấp", "Vừa", "Cao"); mặc định là default_scenario của gói.
        review_cost, block_cost: ghi đè chi phí (block_cost có thể là số hoặc mảng theo từng giao dịch)."""
        if model not in ("v2", "xgb"):
            raise ValueError('model phải là "v2" hoặc "xgb"')
        pkg = self.pkg
        new = self._frame(records)
        feats = build_features(new, pkg["cat_maps"], hist=self._history(new, history))
        X = feats[pkg["xgb_features"]].to_numpy(np.float32)
        amount = new[AMOUNT_COL].to_numpy(np.float64)

        raw = pkg["xgb"].predict_proba(X)[:, 1]
        p_xgb = platt_transform(raw, pkg["platt"]["coef"], pkg["platt"]["intercept"])
        Z = ae_transform(pkg["ae_qt"], feats[pkg["ae_cols"]].to_numpy(np.float64))
        af = ae_features(pkg["ae"], Z, pkg["ae_lat_mean"], pkg["ae_lat_prec"])
        p_v2 = pkg["lr"].predict_proba(lr_input(raw, af, pkg["lr_features"]))[:, 1]

        p = p_v2 if model == "v2" else p_xgb
        sc = pkg["scenarios"][scenario or pkg["default_scenario"]]
        rc = sc["review"] if review_cost is None else review_cost
        bc = scenario_block_cost(sc, amount) if block_cost is None else block_cost
        d, benefit = decide_3tier(p, amount, rc, bc, pkg["analyst_recall"])
        return pd.DataFrame({"p_fraud": p, "decision": ACTIONS[d], "review_priority": benefit, "p_xgb": p_xgb,
                             **af, **{c: feats[c].to_numpy() for c in HISTORY_FEATURES},
                             "flag_f1": raw >= pkg["f1_threshold"], "score_raw": raw})
