"""Aggregate per-video metrics: metrics.csv, gap table, clusters, exploratory correlations, selection.

Usage: python -P aggregate.py --analysis DIR [--ours-prefix ours_] [--summary-out PATH]

Reference videos are every per_video/*.json whose file does not start with the ours prefix.
--summary-out writes an aggregate-only markdown (medians, IQRs, gaps, generic metric names; no titles,
ids, captions or frames) that may be committed to the skill repo.
"""
import argparse, json, math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

SECTIONS = ["source", "hook", "cuts", "events", "camera", "easing", "animation", "style", "colour", "light",
            "text", "loop", "audio", "engagement"]

# metrics used for clustering and the gap table (picture only)
VISUAL = [
    "hook.first_event_s", "hook.first_text_s",
    "cuts.cuts_per_min", "cuts.shot_len_median", "cuts.share_in_shots_over_4s",
    "events.events_per_10s_median", "events.longest_event_gap_s", "events.hold_share_over_2_5s",
    "events.changed_frac_median",
    "camera.pan_share", "camera.zoom_share", "camera.static_share", "camera.parallax_ratio_moving",
    "animation.unique_frame_frac", "animation.animation_fps",
    "style.grid_logical_width", "style.antialias_share", "style.flat_share", "style.dither_checker_share",
    "colour.mean_saturation", "colour.warm_cool_ratio", "colour.distinct_colours_per_frame",
    "colour.palette_chroma_mean", "colour.palette_drift_median",
    "light.lum_top", "light.lum_mid", "light.lum_bot", "light.vignette", "light.glow", "light.outline_share",
    "light.value_range", "light.shadow_p2", "light.highlight_p98",
    "text.text_present_share", "text.text_area_share", "text.text_pos_top", "text.text_pos_bottom",
    "text.chars_on_screen", "text.text_changes_per_10s", "text.text_height_px540",
    "loop.loop_ssim",
]
CLUSTER = [m for m in VISUAL if not m.startswith("hook.") and m not in ("style.grid_logical_width", "animation.animation_fps")]


def flatten(d):
    row = {"file": d["file"]}
    for s in SECTIONS:
        for k, v in (d.get(s) or {}).items():
            if isinstance(v, (int, float, bool, str)) or v is None:
                row[f"{s}.{k}"] = v
    row["colour.lum_hist8"] = json.dumps([round(x, 4) for x in d["colour"]["lum_hist8"]])
    row["colour.palette_lab16"] = json.dumps(d["colour"]["palette_lab16"])
    return row


def iqr(s):
    s = s.dropna()
    return (float(s.quantile(0.25)), float(s.quantile(0.75))) if len(s) else (np.nan, np.nan)


def boot_rho(x, y, n=2000, seed=0):
    rng = np.random.default_rng(seed)
    m = ~(np.isnan(x) | np.isnan(y))
    x, y = x[m], y[m]
    if len(x) < 10 or np.std(x) == 0:
        return np.nan, np.nan, np.nan
    r = stats.spearmanr(x, y).statistic
    bs = []
    for _ in range(n):
        i = rng.integers(0, len(x), len(x))
        if np.std(x[i]) == 0 or np.std(y[i]) == 0:
            continue
        bs.append(stats.spearmanr(x[i], y[i]).statistic)
    return float(r), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def fmt(v, nd=3):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "n/a"
    if isinstance(v, (bool, np.bool_)):
        return "yes" if v else "no"
    if isinstance(v, (int, np.integer)):
        return str(v)
    return f"{v:.{nd}g}" if abs(v) < 1000 else f"{v:.0f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis", required=True)
    ap.add_argument("--ours-prefix", default="ours_")
    ap.add_argument("--summary-out")
    a = ap.parse_args()
    A = Path(a.analysis)
    rows = [flatten(json.loads(p.read_text())) for p in sorted((A / "per_video").glob("*.json"))]
    df = pd.DataFrame(rows)
    df.to_csv(A / "metrics.csv", index=False)
    is_ours = df.file.str.startswith(a.ours_prefix)
    ref, ours = df[~is_ours].reset_index(drop=True), df[is_ours].reset_index(drop=True)
    out = {"n_ref": len(ref), "n_ours": len(ours)}

    # ---------------- distributions
    dist = []
    for m in VISUAL + ["animation.native_fps", "engagement.views_per_day", "engagement.age_days"]:
        s = pd.to_numeric(ref[m], errors="coerce")
        q1, q3 = iqr(s)
        dist.append(dict(metric=m, median=float(s.median()), q1=q1, q3=q3, n=int(s.notna().sum())))
    dd = pd.DataFrame(dist)
    dd.to_csv(A / "distributions.csv", index=False)

    # ---------------- gap table
    gl = ["| metric | ref median | ref IQR | " + " | ".join(f.replace(a.ours_prefix, "").replace(".mp4", "") for f in ours.file)
          + " | ours mean | direction | gap / IQR | flag |",
          "|---|---|---|" + "---|" * len(ours) + "---|---|---|---|"]
    gaps = []
    for r in dist[: len(VISUAL)]:
        m = r["metric"]
        ov = pd.to_numeric(ours[m], errors="coerce")
        om = float(ov.mean()) if ov.notna().any() else np.nan
        w = r["q3"] - r["q1"]
        diff = om - r["median"]
        ratio = abs(diff) / w if w and w > 1e-9 else (np.inf if abs(diff) > 1e-9 else 0)
        flag = bool(np.isfinite(om) and (om < r["q1"] - w or om > r["q3"] + w)) if np.isfinite(w) else False
        outside = bool(np.isfinite(om) and abs(diff) > w)
        gaps.append(dict(metric=m, median=r["median"], q1=r["q1"], q3=r["q3"], ours=om, ratio=ratio,
                         direction=("ours higher" if diff > 0 else "ours lower") if abs(diff) > 1e-9 else "equal",
                         larger_than_iqr=outside))
        gl.append(f"| {m} | {fmt(r['median'])} | {fmt(r['q1'])} to {fmt(r['q3'])} | "
                  + " | ".join(fmt(v) for v in ov) + f" | {fmt(om)} | {gaps[-1]['direction']} | "
                  + (f"{ratio:.2f}" if np.isfinite(ratio) else "inf") + f" | {'**> IQR**' if outside else ''} |")
    gap_md = ("# Gap table: our films vs reference set (exploratory)\n\n"
              f"Reference n = {len(ref)} (source TikTok; target platform YouTube Shorts). Ours n = {len(ours)}.\n"
              "Flag: |ours mean - reference median| is larger than the reference IQR.\n\n" + "\n".join(gl) + "\n")
    (A / "gap_table.md").write_text(gap_md, encoding="utf-8")
    gdf = pd.DataFrame(gaps)
    top_gaps = gdf[np.isfinite(gdf.ratio)].sort_values("ratio", ascending=False).head(8)
    out["top_gaps"] = top_gaps.to_dict("records")

    # ---------------- clusters
    from sklearn.preprocessing import StandardScaler
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    X = ref[CLUSTER].apply(pd.to_numeric, errors="coerce")
    X = X.fillna(X.median())
    keep = X.std() > 1e-9
    X = X.loc[:, keep]
    Z = StandardScaler().fit_transform(X)
    sil = {}
    for k in range(3, 7):
        km = KMeans(k, n_init=20, random_state=0).fit(Z)
        sizes = np.bincount(km.labels_)
        sil[k] = dict(silhouette=float(silhouette_score(Z, km.labels_)), inertia=float(km.inertia_), min_size=int(sizes.min()))
    # best silhouette among k whose smallest cluster has >= 5 videos
    ok = {k: v for k, v in sil.items() if v["min_size"] >= 5} or sil
    k_best = max(ok, key=lambda k: ok[k]["silhouette"])
    km = KMeans(k_best, n_init=20, random_state=0).fit(Z)
    ref["cluster"] = km.labels_
    prof = []
    zdf = pd.DataFrame(Z, columns=X.columns)
    for c in range(k_best):
        zc = zdf[ref.cluster == c].mean()
        top = zc.abs().sort_values(ascending=False).head(6)
        prof.append(dict(cluster=c, n=int((ref.cluster == c).sum()),
                         defining=[dict(metric=m, z=round(float(zc[m]), 2),
                                        median=float(pd.to_numeric(ref.loc[ref.cluster == c, m]).median()),
                                        all_median=float(pd.to_numeric(ref[m]).median())) for m in top.index]))
    out["clusters"] = dict(k=k_best, silhouette=sil, profiles=prof)
    centre_pick = {}
    for c in range(k_best):
        idx = np.where(km.labels_ == c)[0]
        d = np.linalg.norm(Z[idx] - km.cluster_centers_[c], axis=1)
        centre_pick[c] = [int(i) for i in idx[np.argsort(d)]]

    # ---------------- exploratory correlations with views per day
    vpd = pd.to_numeric(ref["engagement.views_per_day"], errors="coerce").values.astype(float)
    age = pd.to_numeric(ref["engagement.age_days"], errors="coerce").values.astype(float)
    lv = np.log1p(vpd)
    q75, q25 = np.nanpercentile(vpd, 75), np.nanpercentile(vpd, 25)
    top_q, bot_q = vpd >= q75, vpd <= q25
    corr = []
    for m in VISUAL:
        x = pd.to_numeric(ref[m], errors="coerce").values.astype(float)
        r, lo, hi = boot_rho(x, lv)
        ra = stats.spearmanr(x, age, nan_policy="omit").statistic if np.nanstd(x) > 0 else np.nan
        qt, qb = np.nanmedian(x[top_q]), np.nanmedian(x[bot_q])
        w = np.nanpercentile(x, 75) - np.nanpercentile(x, 25)
        try:
            p_mw = stats.mannwhitneyu(x[top_q & ~np.isnan(x)], x[bot_q & ~np.isnan(x)]).pvalue
        except ValueError:
            p_mw = np.nan
        same = (np.sign(qt - qb) == np.sign(r)) and w > 0 and abs(qt - qb) >= 0.5 * w
        corr.append(dict(metric=m, rho=r, ci_lo=lo, ci_hi=hi, rho_age=float(ra), top_q_median=float(qt),
                         bottom_q_median=float(qb), mw_p=float(p_mw),
                         reported=bool(np.isfinite(r) and abs(r) >= 0.4 and (lo > 0 or hi < 0) and same)))
    cdf = pd.DataFrame(corr).sort_values("rho", key=lambda s: -s.abs())
    cdf.to_csv(A / "correlations.csv", index=False)
    out["vpd"] = dict(median=float(np.nanmedian(vpd)), q25=float(q25), q75=float(q75),
                      rho_vpd_age=float(stats.spearmanr(vpd, age, nan_policy="omit").statistic),
                      age_min=float(np.nanmin(age)), age_max=float(np.nanmax(age)))
    out["correlations_reported"] = cdf[cdf.reported].to_dict("records")
    out["correlations_top10"] = cdf.head(10).to_dict("records")

    # ---------------- categorical counts
    out["style_class_counts"] = ref["style.style_class"].value_counts().to_dict()
    out["style_class_mean_conf"] = ref.groupby("style.style_class")["style.style_confidence"].mean().round(2).to_dict()
    out["sky_render_counts"] = ref["style.sky_render"].value_counts().to_dict()
    out["pixel_font_counts"] = ref["text.pixel_font"].astype(str).value_counts().to_dict()
    out["caption_band_counts"] = ref["text.caption_band"].astype(str).value_counts().to_dict()
    out["speech_counts"] = ref["audio.speech"].astype(str).value_counts().to_dict()
    out["speech_engine"] = ref["audio.speech_engine"].astype(str).value_counts().to_dict()
    out["grid_detected"] = int(ref["style.grid_native_px"].notna().sum())
    out["grid_low_conf_files"] = int(ref["style.grid_low_confidence"].astype(bool).sum())
    out["animation_step_counts"] = ref["animation.animation_step"].astype(str).value_counts().to_dict()
    cs = pd.to_numeric(ref["audio.cuts_on_onset_share"], errors="coerce")
    ch = pd.to_numeric(ref["audio.onset_chance_share"], errors="coerce")
    out["beat"] = dict(cuts_on_onset_median=float(cs.median()), chance_median=float(ch.median()),
                       wilcoxon_p=float(stats.wilcoxon(cs.dropna(), ch[cs.notna()]).pvalue) if cs.notna().sum() > 5 else None)
    out["ours"] = {r["file"]: {m: r.get(m) for m in ["style.style_class", "text.pixel_font", "audio.speech",
                                                    "style.grid_logical_width", "style.sky_render"]}
                   for r in ours.to_dict("records")}
    t = [json.loads(p.read_text())["timing_s"] for p in sorted((A / "per_video").glob("*.json"))]
    out["timing_mean_s"] = {k: round(float(np.mean([x.get(k, 0) for x in t])), 1) for k in t[0]}
    out["timing_sum_s"] = {k: round(float(np.sum([x.get(k, 0) for x in t])), 0) for k in t[0]}

    # ---------------- selection (private)
    files = ref.file.tolist()
    sel, used = [], set()

    def add(cands, reason, n=1):
        got = 0
        for i in cands:
            if got >= n:
                break
            if files[i] in used:
                continue
            used.add(files[i]); got += 1
            sel.append(dict(file=files[i], reason=reason(i)))

    order_vpd = list(np.argsort(-np.nan_to_num(vpd, nan=-1)))
    add(order_vpd, lambda i: f"top quartile by views/day ({vpd[i]:.0f}/day, rank {order_vpd.index(i) + 1} of {len(files)})", 4)
    add(order_vpd[::-1], lambda i: f"bottom by views/day ({vpd[i]:.1f}/day)", 3)
    for c in range(k_best):
        add(centre_pick[c], lambda i, c=c: f"nearest to centre of cluster {c} (n={prof[c]['n']})")
    still = pd.to_numeric(ref["events.changed_frac_median"]).values
    add(list(np.argsort(still)), lambda i: f"most static (median changed pixels {still[i]*100:.2f}% per 0.1 s)")
    cpm = pd.to_numeric(ref["cuts.cuts_per_min"]).values
    add(list(np.argsort(-cpm)), lambda i: f"most cut-heavy ({cpm[i]:.1f} cuts/min)")
    chroma = pd.to_numeric(ref["colour.palette_chroma_mean"]).values * pd.to_numeric(ref["colour.mean_saturation"]).values
    add(list(np.argsort(-chroma)), lambda i: "most colourful (palette chroma x mean saturation, highest)")
    # fill to 14 with the next video nearest the centre of the largest cluster
    big = int(np.argmax([p["n"] for p in prof]))
    add(centre_pick[big], lambda i: f"fill to 14: second nearest to centre of largest cluster {big} (n={prof[big]['n']})",
        max(0, 14 - len(sel)))
    (A / "selection.json").write_text(json.dumps(dict(n=len(sel), k=k_best, picks=sel), indent=1), encoding="utf-8")
    ref[["file", "cluster"]].to_csv(A / "clusters.csv", index=False)
    (A / "aggregate.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")

    # ---------------- shareable summary (aggregate numbers + generic metric names only)
    if a.summary_out:
        L = ["# Reference study phase 1: aggregate summary", "",
             f"Reference set: n = {len(ref)} vertical short videos (source platform TikTok; our target is YouTube Shorts).",
             "Aggregate numbers only. Measured by `scripts/refstudy/metrics.py`; no frames, titles or creator data here.", "",
             "## Distributions (reference median, IQR) and our films", "",
             "| metric | median | IQR | ours mean | gap / IQR |", "|---|---|---|---|---|"]
        for g in gaps:
            L.append(f"| {g['metric']} | {fmt(g['median'])} | {fmt(g['q1'])} to {fmt(g['q3'])} | {fmt(g['ours'])} | "
                     + (f"{g['ratio']:.2f}" if np.isfinite(g['ratio']) else "inf") + " |")
        L += ["", f"Style class counts (heuristic): {out['style_class_counts']}",
              f"Speech in a 20 s excerpt: {out['speech_counts']}",
              f"Clusters: k = {k_best} (silhouette " + ", ".join(f"k{k}={v['silhouette']:.2f}" for k, v in sil.items()) + ")",
              "", "Exploratory; n is small and correlations with views are hypotheses to test, not rules.", ""]
        Path(a.summary_out).write_text("\n".join(L), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ["n_ref", "n_ours", "style_class_counts", "speech_counts"]}, default=float))


if __name__ == "__main__":
    main()
