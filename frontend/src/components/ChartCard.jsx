export default function ChartCard({ title, value }) {
  return (
    <div className="bg-white p-4 rounded-lg shadow h-48 flex flex-col items-center justify-center">
      <p className="text-gray-600 font-semibold">{title}</p>
      {value !== undefined && (
        <p className="mt-2 text-2xl font-bold text-blue-600">{value}</p>
      )}
    </div>
  );
}
