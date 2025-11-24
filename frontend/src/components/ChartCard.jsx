export default function ChartCard({ title, value }) {
  return (
    <div className="group relative overflow-hidden bg-slate-900 border border-slate-800 rounded-xl p-6 transition-all duration-300 hover:shadow-lg hover:shadow-primary-500/10 hover:border-primary-500/30">
      <div className="absolute top-0 right-0 -mt-4 -mr-4 w-24 h-24 bg-gradient-to-br from-primary-500/10 to-purple-500/10 rounded-full blur-2xl group-hover:from-primary-500/20 group-hover:to-purple-500/20 transition-all duration-500" />

      <h3 className="text-slate-400 text-sm font-medium uppercase tracking-wider mb-2">{title}</h3>

      <div className="flex items-baseline gap-2">
        {value !== undefined ? (
          <span className="text-3xl font-bold text-white tracking-tight group-hover:text-primary-400 transition-colors">
            {value}
          </span>
        ) : (
          <div className="h-8 w-24 bg-slate-800 rounded animate-pulse" />
        )}
      </div>
    </div>
  );
}
