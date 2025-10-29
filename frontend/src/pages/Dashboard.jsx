import { useEffect, useState } from "react";
import ChartCard from "../components/ChartCard";
import { getDashboardCharts } from "../api";

export default function Dashboard() {
  const [charts, setCharts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getDashboardCharts()
      .then((res) => setCharts(res.data))
      .catch((err) => console.error(err))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="p-6">Loading charts...</p>;

  return (
    <div className="p-6">
      <h2 className="text-2xl font-semibold mb-4">Dashboard</h2>
      <div className="grid grid-cols-3 gap-4">
        {charts.map((chart, i) => (
          <ChartCard key={i} title={chart.title} value={chart.value} />
        ))}
      </div>
    </div>
  );
}
