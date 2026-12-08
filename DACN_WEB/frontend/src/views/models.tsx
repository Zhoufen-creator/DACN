import { useState } from 'react'
import { json, search } from '../services/api'
import { useQuery } from '../hooks/useQuery'
import type { Model } from '../types/registry'
import { Badge, Notice, PageHeader, Pager, Section, State, Values } from '../components/ui'
import { useAction } from '../hooks/useAction'

export function ModelsPage() {
  const [offset, setOffset] = useState(0)
  const [chosen, setChosen] = useState<Model>()
  const query = useQuery<Model[]>('/manage/models' + search({ limit:25, offset }))
  const approved = useQuery<{name:string;version:string;sha256:string}[]>('/manage/models/approved')
  const action = useAction(() => { query.refresh(); approved.refresh() })
  return <><PageHeader title="Phiên bản mô hình" description="Đăng ký artifact đã xác nhận và kiểm tra tương thích trước khi kích hoạt."/>
    <Notice {...action}/>
    <Section title="Danh mục đã đăng ký">
      <State loading={query.loading} error={query.error} empty={!query.data?.length} message="Chưa có mô hình được đăng ký.">
        <div className="table-wrap"><table><thead><tr><th>Mô hình</th><th>Phiên bản</th><th>Khả dụng</th><th>Kích hoạt</th><th>Hiệu chỉnh</th><th>Thao tác</th></tr></thead>
          <tbody>{query.data?.map(row => <tr key={row.id}><td><strong>{row.name}</strong></td><td>{row.version}</td><td><Badge value={row.availability}/></td>
            <td>{row.is_active ? 'Đang kích hoạt' : 'Chưa kích hoạt'}</td><td>{row.calibrator_path ? 'Có bộ Platt' : 'Chưa có'}</td>
            <td><div className="actions"><button onClick={() => setChosen(row)}>Chi tiết</button>
              <button disabled={action.busy || row.is_active || row.availability !== 'AVAILABLE'} onClick={() => {
                if (confirm('Dùng phiên bản ' + row.version + ' cho các đánh giá mới?'))
                  void action.run(async () => { await json('/manage/models/' + row.id + '/activate', {}); setChosen(undefined) })
              }}>Kích hoạt</button></div></td></tr>)}</tbody>
        </table></div>
      </State><Pager offset={offset} count={query.data?.length ?? 0} setOffset={setOffset}/>
    </Section>
    {chosen && <Section title={chosen.name + ' · ' + chosen.version} actions={<button onClick={() => setChosen(undefined)}>Đóng</button>}>
      <Values values={{'Artifact': chosen.artifact_path, 'SHA-256': chosen.sha256, 'Calibrator':chosen.calibrator_path,
        'SHA-256 calibrator': chosen.calibrator_sha256, 'Thư viện đã kiểm tra':chosen.libraries,
        'SHAP': chosen.supports_shap ? 'Có khai báo hỗ trợ' : 'Chưa hỗ trợ',
        'Đặc trưng': chosen.feature_schema_json.join(', '), 'Chỉ số bàn giao': chosen.eval_metrics_json }}/>
    </Section>}
    <Section title="Artifact được xác nhận">
      <State loading={approved.loading} error={approved.error} empty={!approved.data?.length} message="Chưa có artifact trong manifest triển khai.">
        <div className="table-wrap"><table><thead><tr><th>Tên</th><th>Phiên bản</th><th>Checksum</th><th>Thao tác</th></tr></thead>
          <tbody>{approved.data?.map(item => <tr key={item.name}><td>{item.name}</td><td>{item.version}</td><td className="break-cell">{item.sha256}</td><td>
            <button disabled={action.busy} onClick={() => {
              if (confirm('Xác minh và đăng ký ' + item.name + '?')) void action.run(() => json('/manage/models/register/' + item.name, {}))
            }}>Đăng ký</button></td></tr>)}</tbody></table></div>
      </State>
    </Section>
  </>
}
