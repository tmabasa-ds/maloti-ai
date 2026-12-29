"""Round 8, part B, as docs/ROUND_8_DESIGN.md says: a small network that sees all sites on the same day, and the last ten days at each.

It needs PyTorch (the `net` extra). Inputs are those of `alike`, the reader's view of each day from the image day back, and the weather of
each earlier day, from the forecast run issued before that day. Nothing from the day before the forecast day or later is used but the forecast."""
from __future__ import annotations

import numpy as np
import pandas as pd
import torch
from torch import nn

from maloti import round3, round7
from maloti.round4 import KEY

DAYS = 10
READING, WEATHER = ["cloud", "snow", "amount"], [f"site_{c}" for c in round7.WEATHER]
COLUMNS = [*round7.CANDIDATES["alike"], "elevation_m"]
# Fixed on the winters that train the first group (docs/ROUND_8_RESULTS.md), before any held-out winter was scored
SETTINGS = {"passes": 8, "rate": 2e-3, "decay": 0.05, "batch": 32, "noise": 0.2, "drop": 0.3, "width": 96, "heads": 4, "layers": 1}
SEEDS = (0, 1, 2)
MAY_MISS = len(round7.ALIKE) + 5 * 3 + 1  # the last columns before the height: the daily readings, which can be blank


def arrays(table: pd.DataFrame, read: pd.DataFrame, weather: pd.DataFrame, sites: pd.DataFrame, lag: int) -> dict[str, np.ndarray]:
    """Everything the network sees as [day, site, ...], sites in the order of their names."""
    ids = pd.Index(sorted(sites.site_id))
    days = pd.DatetimeIndex(sorted(pd.to_datetime(table.date).unique()))
    shape = (len(days), len(ids), -1)

    def grid(f: pd.DataFrame, columns: list[str], back: int = 0) -> np.ndarray:
        at = pd.MultiIndex.from_product([days - pd.Timedelta(days=back), ids], names=["date", "site_id"])
        return f[columns].reindex(at).to_numpy("float32").reshape(shape)
    t, r, w = (f.assign(date=pd.to_datetime(f.date)).set_index(["date", "site_id"]) for f in (table, read, weather))
    past = [np.concatenate([grid(r, READING, lag + k), grid(w, WEATHER, k + 1)], -1) for k in range(DAYS)]
    return {"now": grid(t, COLUMNS), "past": np.stack(past, 2), "y": grid(t, ["y"])[..., 0], "winter": days.year.to_numpy(), "days": days.to_numpy()}


def between(sites: pd.DataFrame) -> torch.Tensor:
    """How far apart two sites are, on the ground and in height."""
    s = sites.sort_values("site_id")
    km, z = round3.distances(s), s.elevation_m.to_numpy()
    up = (z[:, None] - z[None, :]) / 300
    return torch.tensor(np.stack([km / 60, np.exp(-km / 30), np.abs(up), up], -1), dtype=torch.float32)


class Block(nn.Module):
    def __init__(self, width: int, heads: int, drop: float):
        super().__init__()
        self.heads = heads
        self.ask, self.out = nn.Linear(width, 3 * width), nn.Linear(width, width)
        self.space = nn.Sequential(nn.Linear(4, 16), nn.GELU(), nn.Linear(16, heads))
        self.norm1, self.norm2, self.drop = nn.LayerNorm(width), nn.LayerNorm(width), nn.Dropout(drop)
        self.mix = nn.Sequential(nn.Linear(width, 2 * width), nn.GELU(), nn.Dropout(drop), nn.Linear(2 * width, width))

    def forward(self, x, space):
        b, n, d = x.shape
        q, k, v = self.ask(self.norm1(x)).reshape(b, n, 3, self.heads, d // self.heads).permute(2, 0, 3, 1, 4)
        a = (q @ k.transpose(-1, -2)) / (d // self.heads) ** 0.5 + self.space(space).permute(2, 0, 1)[None]
        x = x + self.drop(self.out((a.softmax(-1) @ v).transpose(1, 2).reshape(b, n, d)))
        return x + self.drop(self.mix(self.norm2(x)))


class Network(nn.Module):
    def __init__(self, now: int, past: int, s: dict):
        super().__init__()
        w = s["width"]
        self.now, self.day = nn.Sequential(nn.Linear(now, w), nn.GELU(), nn.Dropout(s["drop"])), nn.Sequential(nn.Linear(past, 32), nn.GELU())
        self.memory, self.join = nn.GRU(32, 32, batch_first=True), nn.Linear(w + 32, w)
        self.blocks = nn.ModuleList(Block(w, s["heads"], s["drop"]) for _ in range(s["layers"]))
        self.out = nn.Sequential(nn.LayerNorm(w), nn.Linear(w, 1))

    def forward(self, now, past, space):
        b, n, t, f = past.shape
        _, h = self.memory(self.day(past.reshape(b * n, t, f)))
        x = self.join(torch.cat([self.now(now), h[0].reshape(b, n, -1)], -1))
        for block in self.blocks:
            x = block(x, space)
        return self.out(x)[..., 0]


class Storm:
    """One network. `fit` takes the days to learn from; scaling comes from those days alone."""

    def __init__(self, sites: pd.DataFrame, seed: int, settings: dict = SETTINGS):
        self.space, self.seed, self.s = between(sites), seed, settings

    def _ready(self, d: dict, at: np.ndarray):
        now, past = np.clip((d["now"][at] - self.m) / self.sd, -6, 6), np.clip((d["past"][at] - self.pm) / self.psd, -6, 6)
        now = np.concatenate([np.nan_to_num(now), np.isnan(now[..., -MAY_MISS - 1:-1])], -1)
        past = np.concatenate([np.nan_to_num(past), np.isnan(past[..., :1]), np.isnan(past[..., 3:4])], -1)[:, :, ::-1].copy()
        return torch.tensor(now, dtype=torch.float32), torch.tensor(past, dtype=torch.float32)

    def fit(self, d: dict, at: np.ndarray) -> Storm:
        s = self.s
        torch.manual_seed(self.seed)
        self.m, self.sd = np.nanmean(d["now"][at], (0, 1)), np.nanstd(d["now"][at], (0, 1)) + 1e-3
        self.pm, self.psd = np.nanmean(d["past"][at], (0, 1, 2)), np.nanstd(d["past"][at], (0, 1, 2)) + 1e-3
        now, past = self._ready(d, at)
        y = torch.tensor(d["y"][at])
        known, y = ~torch.isnan(y), torch.nan_to_num(y)
        self.net = Network(now.shape[-1], past.shape[-1], s)
        opt = torch.optim.AdamW(self.net.parameters(), lr=s["rate"], weight_decay=s["decay"])
        plan = torch.optim.lr_scheduler.OneCycleLR(opt, s["rate"], total_steps=(len(now) // s["batch"] + 1) * s["passes"], pct_start=0.15)
        for _ in range(s["passes"]):
            for b in torch.randperm(len(now)).split(s["batch"]):
                x = now[b] + s["noise"] * torch.randn_like(now[b])
                loss = nn.functional.binary_cross_entropy_with_logits(self.net(x, past[b], self.space), y[b], reduction="none")
                loss = (loss * known[b]).sum() / known[b].sum().clamp(min=1)
                opt.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(self.net.parameters(), 1.0)
                opt.step()
                plan.step()
        return self

    def chances(self, d: dict, at: np.ndarray) -> np.ndarray:
        self.net.eval()
        now, past = self._ready(d, at)
        with torch.no_grad():
            return torch.cat([torch.sigmoid(self.net(now[i:i + 128], past[i:i + 128], self.space)) for i in range(0, len(now), 128)]).numpy()


def long(chances: np.ndarray, d: dict, at: np.ndarray, sites: pd.DataFrame, name: str) -> pd.DataFrame:
    ids = sorted(sites.site_id)
    return pd.DataFrame({"site_id": np.tile(ids, len(at)), "date": np.repeat(d["days"][at], len(ids)), name: chances.ravel()})[[*KEY, name]]
