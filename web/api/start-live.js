// A second clock for the daily live run (docs/LIVE_2027_DESIGN.md). GitHub starts scheduled runs hours late and skips most of them; Vercel's
// cron jobs (web/vercel.json) call this, and this asks GitHub to start the run. It does nothing until both variables are set in Vercel:
//   LIVE_START_TOKEN  a fine-grained GitHub token for this one repository, with "Actions: read and write" and nothing else
//   CRON_SECRET       any long random text; Vercel sends it with every cron call, so that nobody else can use this address
// The run decides for itself whether there is anything to do, so a call too many is harmless.
const RUNS = "https://api.github.com/repos/tmabasa-ds/maloti-ai/actions/workflows/live.yml/dispatches";

module.exports = async (req, res) => {
  const { LIVE_START_TOKEN: token, CRON_SECRET: secret } = process.env;
  if (!token || !secret) return res.status(200).json({ started: false, why: "not set up" });
  if (req.headers.authorization !== `Bearer ${secret}`) return res.status(401).json({ started: false });
  const r = await fetch(RUNS, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "User-Agent": "maloti-clock" },
    body: JSON.stringify({ ref: "main", inputs: { clock: "true" } }),
  });
  if (r.status !== 204 && r.status !== 200) {
    console.error("GitHub did not start the run:", r.status, await r.text());
    return res.status(502).json({ started: false, status: r.status });
  }
  return res.status(200).json({ started: true });
};
