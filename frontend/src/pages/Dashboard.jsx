import { Bar, Doughnut } from 'react-chartjs-2';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { Alert, Badge, Empty, PageHeader, Spinner, StatCard } from '../components/ui';
import { PALETTE, dateLabel, money, monthLabel } from '../format';
import { useAsync } from '../useAsync';

const PRIORITY_TONE = { high: 'danger', medium: 'warning', low: 'success' };

export default function Dashboard() {
  const { data, loading, error, reload } = useAsync(() => api.get('/dashboard'), []);

  if (loading) return <Spinner label="Loading your dashboard…" />;
  if (error) {
    return (
      <>
        <PageHeader title="Dashboard" subtitle="Your finances at a glance" />
        <Alert>{`Could not load dashboard data. ${error}`}</Alert>
        <button type="button" className="btn btn-outline-primary" onClick={reload}>Try again</button>
      </>
    );
  }

  const cur = data.currency;
  const fmt = (v, d = 0) => money(v, cur, d);
  const budget = data.budget;
  const hasData = data.totals.income > 0 || data.totals.expenses > 0;
  const next = data.prediction?.next_month;

  return (
    <>
      <PageHeader title="Dashboard" subtitle="Your finances at a glance" />

      {!hasData && (
        <Alert type="info">
          Welcome! Start by <Link to="/income">adding your income</Link> and <Link to="/expenses">recording expenses</Link>.
          Charts and AI insights appear as soon as you have data.
        </Alert>
      )}

      <div className="row g-3 mb-4">
        <div className="col-12 col-sm-6 col-xl-3">
          <StatCard label="Total income" value={fmt(data.totals.income)} tone="success" icon="↑"
            hint={`This month: ${fmt(data.this_month.income)}`} />
        </div>
        <div className="col-12 col-sm-6 col-xl-3">
          <StatCard label="Total expenses" value={fmt(data.totals.expenses)} tone="danger" icon="↓"
            hint={`This month: ${fmt(data.this_month.expenses)}`} />
        </div>
        <div className="col-12 col-sm-6 col-xl-3">
          <StatCard label="Current balance" value={fmt(data.totals.balance)} tone={data.totals.balance >= 0 ? 'primary' : 'warning'} icon="₹" />
        </div>
        <div className="col-12 col-sm-6 col-xl-3">
          <StatCard
            label="Monthly budget"
            value={budget ? fmt(budget.amount) : 'Not set'}
            tone="info"
            icon="◔"
            hint={budget ? `${fmt(budget.spent)} spent (${budget.percent}%)` : undefined}
          />
          {!budget && <Link to="/budgets" className="small">Set a budget →</Link>}
        </div>
      </div>

      <div className="row g-3 mb-4">
        <div className="col-lg-5">
          <div className="card h-100">
            <div className="card-header">Expense distribution (last 6 months)</div>
            <div className="card-body">
              {data.distribution.length ? (
                <div className="chart-box">
                  <Doughnut
                    data={{
                      labels: data.distribution.map((d) => d.category),
                      datasets: [{ data: data.distribution.map((d) => d.total), backgroundColor: PALETTE, borderWidth: 0 }],
                    }}
                    options={{
                      plugins: {
                        legend: { position: 'bottom' },
                        tooltip: { callbacks: { label: (c) => ` ${c.label}: ${fmt(c.parsed)}` } },
                      },
                    }}
                  />
                </div>
              ) : (
                <Empty>No expenses yet.</Empty>
              )}
            </div>
          </div>
        </div>
        <div className="col-lg-7">
          <div className="card h-100">
            <div className="card-header">Monthly spending</div>
            <div className="card-body">
              <div className="chart-box">
                <Bar
                  data={{
                    labels: data.monthly.map((m) => monthLabel(m.month)),
                    datasets: [{ label: 'Spent', data: data.monthly.map((m) => m.total), backgroundColor: '#4f46e5', borderRadius: 6 }],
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

      <div className="row g-3">
        <div className="col-lg-4">
          <div className="card h-100">
            <div className="card-header">Upcoming expense prediction</div>
            <div className="card-body">
              {next ? (
                <>
                  <div className="text-muted small">Predicted for {monthLabel(next.month)}</div>
                  <div className="display-6 fw-bold">{fmt(next.amount)}</div>
                  <div className="mt-2">
                    <Badge tone="secondary">{data.prediction.model.replace('_', ' ')}</Badge>{' '}
                    <Badge tone={data.prediction.confidence === 'high' ? 'success' : data.prediction.confidence === 'medium' ? 'warning' : 'secondary'}>
                      {data.prediction.confidence} confidence
                    </Badge>
                  </div>
                  <Link to="/predictions" className="btn btn-outline-primary btn-sm mt-3">View forecast</Link>
                </>
              ) : (
                <Empty>Add expenses to unlock AI predictions.</Empty>
              )}
            </div>
          </div>
        </div>

        <div className="col-lg-8">
          <div className="card h-100">
            <div className="card-header">Recent transactions</div>
            <div className="table-responsive">
              <table className="table align-middle mb-0">
                <thead>
                  <tr><th>Date</th><th>Description</th><th>Category</th><th className="text-end">Amount</th></tr>
                </thead>
                <tbody>
                  {data.recent.map((t) => (
                    <tr key={`${t.type}-${t.id}`}>
                      <td className="text-nowrap">{dateLabel(t.txn_date)}</td>
                      <td>{t.title}</td>
                      <td>{t.category ? <Badge>{t.category}</Badge> : <Badge tone="success">Income</Badge>}</td>
                      <td className={`text-end fw-medium ${t.type === 'income' ? 'text-success' : 'text-danger'}`}>
                        {t.type === 'income' ? '+' : '−'}{fmt(t.amount, 2)}
                      </td>
                    </tr>
                  ))}
                  {!data.recent.length && (
                    <tr><td colSpan={4}><Empty>No transactions yet.</Empty></td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div className="col-12">
          <div className="card">
            <div className="card-header d-flex justify-content-between">
              <span>AI saving suggestions</span>
              <Link to="/suggestions" className="small fw-normal">See all</Link>
            </div>
            <div className="card-body">
              <div className="row g-3">
                {data.suggestions.map((s) => (
                  <div className="col-md-6" key={s.id}>
                    <div className={`card suggestion ${s.priority} h-100 bg-light`}>
                      <div className="card-body py-3">
                        <div className="d-flex justify-content-between gap-2">
                          <strong>{s.title}</strong>
                          <Badge tone={PRIORITY_TONE[s.priority]}>{s.priority}</Badge>
                        </div>
                        <div className="small text-muted mt-1">{s.message}</div>
                      </div>
                    </div>
                  </div>
                ))}
                {!data.suggestions.length && (
                  <Empty>Suggestions will appear once you have income and expenses. <Link to="/suggestions">Generate now</Link></Empty>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
