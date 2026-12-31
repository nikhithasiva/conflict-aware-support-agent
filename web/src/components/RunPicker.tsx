interface RunPickerProps {
  repeats: number[];
  repeat: number;
  subject: string;
  onChange: (repeat: number) => void;
}

export function RunPicker({ repeats, repeat, subject, onChange }: RunPickerProps) {
  if (repeats.length < 2) return null;
  return (
    <div className="run-picker" role="group" aria-label="Which run is shown">
      <span>
        Every {subject} was run {repeats.length} times. Showing
      </span>
      <span className="segmented">
        {repeats.map((number) => (
          <button
            key={number}
            type="button"
            aria-pressed={number === repeat}
            onClick={() => onChange(number)}
          >
            Run {number}
          </button>
        ))}
      </span>
    </div>
  );
}
