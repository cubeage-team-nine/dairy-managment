export default function FeedComparison({ calculation }) {
  const { inputs, entries, required, reason, actual, difference, version } = calculation
  return (
    <div className="space-y-2 rounded-lg border bg-white p-4 text-sm">
      <p className="font-semibold">Feed log comparison ? {inputs.record_date}</p>
      <p>Estimate {required} kg DM</p>
      {reason ? <p className="text-stone-600">{reason}</p> : (
        <div className="grid grid-cols-2 gap-2 bg-green-50 p-3">
          <p>Logged dry matter <strong className="block">{actual} kg</strong></p>
          <p>Logged minus estimate <strong className="block">{difference > 0 ? '+' : ''}{difference} kg</strong></p>
        </div>
      )}
      <details className="text-xs">
        <summary className="cursor-pointer text-green-800">Inputs and sources ? {version}</summary>
        <p className="my-2">Saved manual inputs {inputs.liveWeight} kg, {inputs.milkYield} L, {inputs.milkFat}% fat, {inputs.lactationStage} stage, {inputs.roughagePercent}% roughage.</p>
        {entries.map(row => <p key={row.id}>{row.name} ? {row.quantity} {row.unit} ? {row.percent == null ? 'Unknown percentage' : row.percent + '%'} ? {row.dry_kg == null ? 'Unavailable' : row.dry_kg + ' kg DM'}</p>)}
      </details>
    </div>
  )
}
