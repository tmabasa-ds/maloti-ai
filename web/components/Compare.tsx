export type Bar = { name: string; v: number; text: string; ours?: boolean };

/** Labelled bars in groups, all on one scale: each bar says its own number, so it reads without an axis. */
export function Compare({ groups, max }: { groups: { title: string; bars: Bar[] }[]; max: number }) {
  return (
    <div className="bars">
      {groups.map((g) => (
        <div key={g.title} className="bars-group">
          <p className="bars-title">{g.title}</p>
          {g.bars.map((b) => (
            <div key={b.name} className={b.ours ? "bars-row ours" : "bars-row"}>
              <span className="bars-name">{b.name}</span>
              <span className="bars-track"><span style={{ width: `${(100 * b.v) / max}%` }} /></span>
              <span className="bars-text">{b.text}</span>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
