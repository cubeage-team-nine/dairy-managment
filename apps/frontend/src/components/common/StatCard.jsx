import { TrendingUp } from 'lucide-react'

function StatCard({
  title,
  value,
  subtitle,
  icon: Icon,
  trendIcon: TrendIcon = TrendingUp,
}) {
  return (
    <div className="dairy-metric">
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm text-gray-500">{title}</p>

        {Icon && (
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-green-50 text-green-700">
            <Icon size={19} />
          </div>
        )}
      </div>

      <h2 className="mt-2 break-words text-xl font-bold tabular-nums text-[#1b4332] sm:text-2xl">
        {value}
      </h2>

      {subtitle && (
        <p className="mt-1 flex items-start gap-1.5 text-xs text-muted-foreground">
          <TrendIcon size={13} className="mt-0.5 shrink-0" />
          {subtitle}
        </p>
      )}
    </div>
  )
}

export default StatCard