import { Fragment } from 'react';

/** Tiny safe renderer: **bold**, `code`, line breaks and "- " bullets. No dangerouslySetInnerHTML. */
function inline(line, keyPrefix) {
  return line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
    const key = `${keyPrefix}-${i}`;
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) return <strong key={key}>{part.slice(2, -2)}</strong>;
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2)
      return <code key={key} className="font-mono text-mono-md">{part.slice(1, -1)}</code>;
    return <Fragment key={key}>{part}</Fragment>;
  });
}

export default function RichText({ text }) {
  const lines = String(text ?? '').split('\n');
  return (
    <>
      {lines.map((line, i) => {
        const bullet = /^\s*[-*•]\s+(.*)$/.exec(line);
        return (
          <Fragment key={i}>
            {bullet ? <span className="block pl-3">• {inline(bullet[1], i)}</span> : inline(line, i)}
            {!bullet && i < lines.length - 1 && <br />}
          </Fragment>
        );
      })}
    </>
  );
}
