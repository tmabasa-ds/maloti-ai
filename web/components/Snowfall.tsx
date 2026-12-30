import Link from "next/link";
import { Compare } from "@/components/Compare";
import { Block, Section } from "@/components/Ui";
import data from "@/data/snowfall.json";
import { count } from "@/lib/format";

const whole = (v: number) => `${Math.round(v * 100)}%`;
const NAMES = { maloti: "Maloti", ecmwf: "ECMWF", noaa: "NOAA" } as const;

/** Results page: will fresh snow fall? Its own counts and errors, apart from snow lying on the ground. */
export function Snowfall() {
  const rows = (Object.keys(NAMES) as (keyof typeof NAMES)[]).map((k) => {
    const c = data.calls[k], found = Math.round(c.caught * data.snowfalls);
    return { key: k, name: NAMES[k], ours: k === "maloti", found, missed: data.snowfalls - found, wrong: c.called - found, right: c.right };
  });
  const bars = (title: string, f: (r: (typeof rows)[number]) => number, share: boolean) => ({
    title, bars: rows.map((r) => ({ name: r.name, ours: r.ours, v: f(r), text: share ? `${f(r)} (${Math.round((100 * f(r)) / data.snowfalls)}%)` : count(f(r)) })),
  });
  const us = rows[0]!;
  const own = data.own_record;
  const ownWrong = (k: keyof typeof NAMES) => own.calls[k].called - Math.round(own.calls[k].caught * own.snowfalls);
  return (
    <div id="snowfall" className="is-snowfall">
    <Section title={<>Snowfall <span className="accent">forecasts</span></>}
      intro={<>The second question is whether fresh snow will fall. We count a snowfall when ground that was bare shows new snow at the next clear satellite view. On 2025 and 2026, Sentinel-2 saw {count(data.snowfalls)} snowfalls in {count(data.cases)} cases of bare ground. These winters did not teach the model, but they had been scored before, so this is not a blind test.</>}>
      <Block title="Snowfalls found and missed" note={<>A forecast counts as saying snowfall when it gives a chance of 50% or more. ECMWF, the European weather centre, and NOAA, the US weather agency, were both fitted to past snow at each site.</>}>
        <Compare max={data.snowfalls} groups={[
          bars(`Snowfall found, out of ${count(data.snowfalls)}`, (r) => r.found, true),
          bars("Snowfall missed", (r) => r.missed, true),
          bars("False alarms (said snowfall, none was seen)", (r) => r.wrong, false),
        ]} />
        <p className="sub" style={{ marginTop: 18 }}>Maloti found about {Math.round((10 * us.found) / data.snowfalls)} in every 10 snowfalls, and was right {whole(us.right)} of the times it said one would come.</p>
        <p className="sub" style={{ marginTop: 12 }}>On our own satellite snow record, which sees less detail, Maloti found {whole(own.calls.maloti.caught)} and ECMWF {whole(own.calls.ecmwf.caught)}, with {ownWrong("maloti")} false alarms against {ownWrong("ecmwf")}.</p>
      </Block>
    </Section>
    </div>
  );
}

/** The snowfall figures for scientists: the second record and the error scores. */
export function SnowfallDetail() {
  const own = data.own_record;
  const over = [["ECMWF’s main forecast", data.over.ecmwf], ["ECMWF’s ensemble", data.over.ecmwf_ens], ["NOAA’s ensemble", data.over.noaa], ["Our previous snowfall model", data.over.version2]] as const;
  return (
    <>
      <Block title="The same check on our own snow record" note={<>Our own record comes from NASA’s MODIS satellites, which pass every day but see less detail. It has {count(own.snowfalls)} snowfalls in the same two winters.</>}>
        <p className="sub">On this record Maloti made {whole(own.over.ecmwf.removed)} less error than ECMWF’s main forecast (95% range {whole(own.over.ecmwf.range[0]!)} to {whole(own.over.ecmwf.range[1]!)}) and {whole(own.over.noaa.removed)} less than NOAA’s ({whole(own.over.noaa.range[0]!)} to {whole(own.over.noaa.range[1]!)}).</p>
      </Block>
      <Block title="Snowfall error compared with other forecasts" note={<>How much less error Maloti made on Sentinel-2’s snowfalls, by the Brier score, with the 95% range.</>}>
        <div className="scroll">
          <table className="tight">
            <thead><tr><th>Compared with</th><th className="num">Less error</th><th className="num">95% range</th></tr></thead>
            <tbody>
              {over.map(([name, g]) => (
                <tr key={name}><td>{name}</td><td className="num">{whole(g.removed)}</td><td className="num">{g.range[0]! < 0 && g.range[0]! > -0.005 ? `\u2212${(-100 * g.range[0]!).toFixed(1)}%` : whole(g.range[0]!)} to {whole(g.range[1]!)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="sub" style={{ marginTop: 18 }}>When ECMWF’s forecast is put through our own method it does as well as Maloti. The gain comes from how the forecast is used, not from a better weather forecast. A range that reaches below zero means the lead is not certain.</p>
      </Block>
    </>
  );
}

/** The home page: snowfall's headline figures, beside the result for snow on the ground. */
export function SnowfallSummary() {
  const us = data.calls.maloti;
  return (
    <div className="is-snowfall">
    <Section title={<>Will fresh <span className="accent">snow fall?</span></>}
      intro={<>A second model forecasts snowfall. It was checked against Sentinel-2 on the winters of 2025 and 2026, which did not teach it. They had been scored before, so this is not a blind test.</>}>
      <dl className="stats">
        <div><dt>of snowfalls found</dt><dd>{whole(us.caught)}</dd></div>
        <div><dt>lower average error than ECMWF’s forecast, fitted to past snow</dt><dd>{whole(data.over.ecmwf.removed)}</dd></div>
        <div><dt>of its snowfall calls were right</dt><dd>{whole(us.right)}</dd></div>
      </dl>
      <div className="proof-foot">
        <p>The gain comes from how the forecast is used: ECMWF’s forecast put through our method does as well.</p>
        <p><Link href="/evidence/#snowfall" className="hero-down">See the snowfall results<span aria-hidden="true">{"\u2192"}</span></Link></p>
      </div>
    </Section>
    </div>
  );
}
