interface Props {
  score: number;
  label: string;
  size?: number;
  color?: string;
}

export function AtsScoreRing({ score, label, size = 100, color }: Props) {
  const radius = (size - 10) / 2;
  const circumference = 2 * Math.PI * radius;
  const fill = Math.min(Math.max(score, 0), 100);
  const dashOffset = circumference - (fill / 100) * circumference;

  const ringColor = color ?? (
    score >= 75 ? 'var(--accent-emerald)' :
    score >= 50 ? 'var(--accent-amber)' :
    'var(--accent-rose)'
  );

  const scoreColor = color ?? (
    score >= 75 ? '#34d399' :
    score >= 50 ? '#fbbf24' :
    '#fb7185'
  );

  return (
    <div className="ats-score-ring" style={{ width: size, height: size }}>
      <svg width={size} height={size}>
        {/* Track */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--bg-elevated)"
          strokeWidth={8}
        />
        {/* Progress */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={ringColor}
          strokeWidth={8}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          style={{ transition: 'stroke-dashoffset 0.6s ease' }}
        />
      </svg>
      <div className="ats-score-value" style={{ color: scoreColor }}>
        <span style={{ fontSize: size * 0.22, fontWeight: 700, lineHeight: 1 }}>
          {Math.round(score)}%
        </span>
        <span className="ats-score-label">{label}</span>
      </div>
    </div>
  );
}
