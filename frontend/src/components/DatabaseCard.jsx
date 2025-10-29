export default function DatabaseCard({ name, host, status }) {
  return (
    <div className="bg-white p-4 rounded-lg shadow">
      <h3 className="font-bold text-lg">{name}</h3>
      <p className={`mt-2 font-semibold ${status === "Connected" ? "text-green-600" : "text-red-600"}`}>
        {status}
      </p>
    </div>
  );
}
