interface RepeatSwitchProps {
  repeats: number[];
  repeat: number;
  onChange: (repeat: number) => void;
}

/** Each test was repeated; this stays folded away until someone wants another repeat. */
export function RepeatSwitch({ repeats, repeat, onChange }: RepeatSwitchProps) {
  if (repeats.length < 2) return null;
  return (
    <details className="repeat-switch">
      <summary>
        Showing {repeat} of {repeats.length} repeats — change
      </summary>
      <div className="segmented" role="group" aria-label="Which repeat is shown">
        {repeats.map((number) => (
          <button
            key={number}
            type="button"
            aria-pressed={number === repeat}
            onClick={() => onChange(number)}
          >
            Repeat {number}
          </button>
        ))}
      </div>
    </details>
  );
}
