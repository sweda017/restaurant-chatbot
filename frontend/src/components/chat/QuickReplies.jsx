export default function QuickReplies({ replies, onPick, disabled }) {
  return (
    <div className="px-gutter-md py-2 bg-light-surface-container-low border-t border-light-outline-variant flex flex-wrap items-center gap-1.5">
      {replies.map((r) => (
        <button
          key={r.label}
          type="button"
          disabled={disabled}
          onClick={() => onPick(r.text)}
          className="px-3 py-1 rounded-full bg-light-surface-container-lowest text-light-primary border border-light-outline-variant font-label text-label-sm hover:bg-light-surface-variant disabled:opacity-50 transition-colors"
        >
          {r.label}
        </button>
      ))}
    </div>
  );
}
