import type { ActionsBundle, ScenarioSet } from "../../types/ActionsBundle";
import { setName } from "../../lib/vocabulary";

interface RoundPickerProps {
  bundle: ActionsBundle;
  current: ScenarioSet;
  onChange: (set: ScenarioSet) => void;
}

export function RoundPicker({ bundle, current, onChange }: RoundPickerProps) {
  return (
    <div className="run-picker" role="group" aria-label="Test set">
      <span>Test set</span>
      <span className="segmented">
        {bundle.sets.map((set) => (
          <button
            key={set.id}
            type="button"
            aria-pressed={set.id === current.id}
            onClick={() => onChange(set)}
          >
            {setName(set)}
          </button>
        ))}
      </span>
    </div>
  );
}
