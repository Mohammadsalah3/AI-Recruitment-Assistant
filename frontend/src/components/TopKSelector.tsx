const OPTIONS = [1, 2, 3, 5, 10, 15, 20];

interface TopKSelectorProps {
  value: number;
  onChange: (value: number) => void;
  disabled?: boolean;
}

export default function TopKSelector({ value, onChange, disabled }: TopKSelectorProps) {
  return (
    <div>
      <label htmlFor="top-k" className="mb-2 block text-sm font-medium text-gray-700">
        Number of candidates to return
      </label>
      <select
        id="top-k"
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:bg-gray-50 disabled:text-gray-400"
      >
        {OPTIONS.map((option) => (
          <option key={option} value={option}>
            Top {option}
          </option>
        ))}
      </select>
    </div>
  );
}
