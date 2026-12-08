import { useState } from 'react';
import { Bar, Doughnut, Line } from 'react-chartjs-2';
import { api } from '../api';
import { useAuth } from '../auth';
import { Alert, Badge, Empty, PageHeader, Spinner, StatCard } from '../components/ui';
import { PALETTE, dateLabel, money, monthLabel } from '../format';
import { useAsync } from '../useAsync';

export default function Analytics() {
  const { user } = useAuth();
  const cur = user.currency;
  const fmt = (v, d = 0) => money(v, cur, d);
  const [months, setMonths] = useState(6);
  const { data, loading, error } = useAsync(() => api.get('/analytics', { months }), [months]);
  const [downloading, setDownloading] = useState('');
  const [dlError, setDlError] = useState('');

  const download = async (type) => {
    setDownloading(type);
    setDlError('');
    try {
      await api.download('/reports/export', { type }, `${type}_report.csv`);
    } catch (err) {
      setDlError(err.message);
    } finally {
      setDownloading('');
    }
  };

  return (
    <>
      <PageHeader title="Analytics & reports" subtitle="Spending patterns, unusual expenses and exports">
        <select className="form-select w-auto no-print" value={months} onChange={(e) => setMonths(Number(e.target.value))} aria-label="Period">
          <option value={3}>Last 3 months</option>
          <option value={6}>Last 6 months</option>
          <option value={12}>Last 12 months</option>
        </select>
        <button className="btn btn-outline-secondary no-print" onClick={() => download('expenses')} disabled={Boolean(downloading)}>
          {downloading === 'expenses' ? 'Preparing…' : 'Export expenses (CSV)'}
        </button>
        <button className="btn btn-outline-secondary no-print" onClick={() => download('income')} disabled={Boolean(downloading)}>
          {downloading === 'income' ? 'Preparing…' : 'Export income (CSV)'}
        </button>
        <button className="btn btn-primary no-print" onClick={() => window.print()}>Print report</button>
      </PageHeader>
      <Alert onClose={() => setDlError('')}>{dlError}</Alert>

      {loading ? (
        <Spinner label="Analysing your spending…" />
      ) : error ? (
        <Alert>{error}</Alert>
      ) : !data.ready ? (
        <div className="card"><div className="card-body"><Empty>{data.message}</Empty></div></div>
      ) : (
        <>
          <div className="row g-3 mb-3">
            <div className="col-6 col-xl-3"><StatCard label="Total spent" value={fmt(data.total)} tone="danger" icon="↓" hint={`Last ${data.months} months`} /></div>
            <div className="col-6 col-xl-3"><StatCard label="Average per month" value={fmt(data.average_monthly)} tone="primary" icon="◔" /></div>
            <div className="col-6 col-xl-3">
              <StatCard label="Top category" value={data.top_category.category} tone="warning" icon="★"
                hint={`${fmt(data.top_category.total)} (${data.top_category.share}%)`} />
            </div>
            <div className="col-6 col-xl-3">
              <StatCard label="Month-over-month" tone={data.mom_change_percent > 0 ? 'danger' : 'success'} icon="⇅"
                value={data.mom_change_percent == null ? 'n/a' : `${data.mom_change_percent > 0 ? '+' : ''}${data.mom_change_percent}%`}
                hint="Last two complete months" />
            </div>
          </div>

          <div className="row g-3 mb-3">
            <div className="col-lg-5">
              <div className="card h-100">
                <div className="card-header">High-spending categories</div>
                <div className="card-body">
                  <div className="chart-box">
                    <Doughnut
                      data={{
                        labels: data.categories.map((c) => c.category),
                        datasets: [{ data: data.categories.map((c) => c.total), backgroundColor: PALETTE, borderWidth: 0 }],
                      }}
                      options={{ plugins: { legend: { position: 'bottom' }, tooltip: { callbacks: { label: (c) => ` ${c.label}: ${fmt(c.parsed)}` } } } }}
                    />
                  </div>
                </div>
              </div>
            </div>
            <div className="col-lg-7">
              <div className="card h-100">
                <div className="card-header">Monthly spending trend</div>
                <div className="card-body">
                  <div className="chart-box">
                    <Line
                      data={{
                        labels: data.monthly.map((m) => monthLabel(m.month)),
                        datasets: [{ label: 'Spent', data: data.monthly.map((m) => m.total), borderColor: '#4f46e5',
                          backgroundColor: 'rgba(79,70,229,0.12)', fill: true, tension: 0.3 }],
                      }}
                      options={{
                        plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => ` ${fmt(c.parsed.y)}` } } },
                        scales: { y: { beginAtZero: true, ticks: { callback: (v) => fmt(v) } } },
                      }}
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="row g-3 mb-3">
            <div className="col-lg-7">
              <div className="card h-100">
                <div className="card-header">Income vs expenses</div>
                <div className="card-body">
                  <div className="chart-box">
                    <Bar
                      data={{
                        labels: data.income_vs_expense.map((m) => monthLabel(m.month)),
                        datasets: [
                          { label: 'Income', data: data.income_vs_expense.map((m) => m.income), backgroundColor: '#10b981', borderRadius: 4 },
                          { label: 'Expenses', data: data.income_vs_expense.map((m) => m.expense), backgroundColor: '#ef4444', borderRadius: 4 },
                        ],
                      }}
                      options={{
                        plugins: { tooltip: { callbacks: { label: (c) => ` ${c.dataset.label}: ${fmt(c.parsed.y)}` } } },
                        scales: { y: { beginAtZero: true, ticks: { callback: (v) => fmt(v) } } },
                      }}
                    />
                  </div>
                </div>
              </div>
            </div>
            <div className="col-lg-5">
              <div className="card h-100">
                <div className="card-header">Spending habits</div>
                <ul className="list-group list-group-flush">
                  <li className="list-group-item d-flex justify-content-between"><span>Average per day</span><strong>{fmt(data.habits.average_daily)}</strong></li>
                  <li className="list-group-item d-flex justify-content-between"><span>Average transaction</span><strong>{fmt(data.habits.average_transaction)}</strong></li>
                  <li className="list-group-item d-flex justify-content-between"><span>Weekend share of spending</span><strong>{data.habits.weekend_share}%</strong></li>
                  <li className="list-group-item d-flex justify-content-between"><span>Busiest weekday</span><strong>{data.habits.busiest_weekday}</strong></li>
                  <li className="list-group-item d-flex justify-content-between gap-2">
                    <span>Biggest expense</span>
                    <strong className="text-end">{data.habits.biggest_expense.description}<br />
                      <small className="text-muted fw-normal">{fmt(data.habits.biggest_expense.amount)} · {dateLabel(data.habits.biggest_expense.date)}</small>
                    </strong>
                  </li>
                </ul>
              </div>
            </div>
          </div>

          <div className="row g-3">
            <div className="col-lg-5">
              <div className="card h-100">
                <div className="card-header">Category breakdown</div>
                <div className="table-responsive">
                  <table className="table mb-0">
                    <thead><tr><th>Category</th><th className="text-end">Total</th><th className="text-end">Share</th></tr></thead>
                    <tbody>
                      {data.categories.map((c) => (
                        <tr key={c.category}><td>{c.category} <small className="text-muted">({c.count})</small></td>
                          <td className="text-end">{fmt(c.total)}</td><td className="text-end">{c.share}%</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
            <div className="col-lg-7">
              <div className="card h-100">
                <div className="card-header">Unusual expenses detected</div>
                <div className="table-responsive">
                  <table className="table mb-0 align-middle">
                    <thead><tr><th>Date</th><th>Description</th><th className="text-end">Amount</th><th className="text-end">Typical</th></tr></thead>
                    <tbody>
                      {data.anomalies.map((a) => (
                        <tr key={a.id}>
                          <td className="text-nowrap">{dateLabel(a.date)}</td>
                          <td>{a.description} <Badge tone="warning">{a.category}</Badge><div className="small text-muted">{a.reason}</div></td>
                          <td className="text-end fw-medium text-danger">{fmt(a.amount, 2)}</td>
                          <td className="text-end text-muted">{fmt(a.typical, 2)}</td>
                        </tr>
                      ))}
                      {!data.anomalies.length && <tr><td colSpan={4}><Empty>No unusual expenses found. 🎉</Empty></td></tr>}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </>
  );
}
