"""judge_labels: a person's own grades of drafts, and how the AI judge is measured against them.

    python3 -m premarket judge label <day> <draft> <criterion> pass|fail --by <name> [--note <why>]
    python3 -m premarket judge calibrate

A person grades a draft on one criterion with `label`. The grade goes to evals/golden/judge_labels.json with the draft's
text, stored once under the key <day>/<draft>@<first 12 characters of its sha256>, so a calibration can be repeated after
the run is cleared. Nothing else is ever written by `label`. The agent can neither read nor write that file.

`calibrate` runs the judge on every labelled draft and compares its majority verdicts with the person's grades,
criterion by criterion. Agreement alone is unsafe: when 10% of drafts are bad, a judge that passes everything agrees 90%
of the time and catches nothing. So each criterion gets
  catch rate  of the drafts the person failed, the share the judge failed (a split does not count as a catch)
  pass rate   of the drafts the person passed, the share the judge passed
each with a 95% Wilson interval, and Cohen's kappa, which discounts the agreement a judge gets by chance, besides plain
agreement. The result is runs/judge_calibration.json. The judge counts as calibrated only when every criterion has enough
fail labels and pass labels and meets every bar in config/judge.json (premarket/judge/judge.py: calibration_status).

Fail labels are rare in real runs, so they usually have to be seeded: write deliberately bad drafts, one fault each, put
them in runs/<day>/drafts/, and label them.

Grades are independent: the person labels a draft without looking at the judge's verdict. Grading the same draft and
criterion again replaces the earlier grade for the calibration. Both stay in the file, with who and when.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from premarket.core.atomic import write_text
from premarket.judge.judge import (
    CALIBRATION_FILE,
    SEED_ADVICE,
    VERDICTS,
    JudgeError,
    announce,
    calibration_status,
    counted,
    decode,
    first_error,
    grade_drafts,
    locate,
    make_asker,
    measured_with,
    need_day,
    percent,
    read_json_file,
    read_rubric,
    read_settings,
    shown,
    usage_of,
)
from premarket.core.timeutil import iso_z


# ---- the numbers ---------------------------------------------------------------------------------------------
def cohens_kappa(pairs):
    """Agreement beyond chance between two graders, from (first, second) labels. None when it is not defined: no pairs,
    or both graders always gave one and the same label (chance explains it all, and 1 - 1 is 0)."""
    n = len(pairs)
    if n == 0:
        return None
    observed = sum(1 for first, second in pairs if first == second) / n
    first_counts, second_counts = Counter(first for first, _ in pairs), Counter(second for _, second in pairs)
    chance = sum(first_counts[label] * second_counts[label] for label in first_counts) / (n * n)
    if chance >= 1:
        return None
    return round((observed - chance) / (1 - chance), 4)


def wilson(successes, total, z=1.96):
    """The 95% Wilson score interval for a share, as [low, high]. None when there is nothing to count."""
    if total == 0:
        return None
    share = successes / total
    spread = 1 + z * z / total
    centre = (share + z * z / (2 * total)) / spread
    margin = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total)) / spread
    return [round(max(0.0, centre - margin), 4), round(min(1.0, centre + margin), 4)]


def share_of(hits, total):
    return round(hits / total, 4) if total else None


def measures_of(rows):
    """What one criterion shows, from rows of (draft_key, the person's label, the judge's verdict).

    catch_rate is the share of the person's fails that the judge failed, pass_rate the share of the person's passes that
    the judge passed, each with its Wilson interval. A split is never a catch and never a pass, and it counts as a third
    answer for kappa. A share with nothing to count is None."""
    fails = [judge for _, person, judge in rows if person == "fail"]
    passes = [judge for _, person, judge in rows if person == "pass"]
    caught, kept = fails.count("fail"), passes.count("pass")
    return {"n": len(rows), "fail_labels": len(fails), "pass_labels": len(passes),
            "agreement": share_of(sum(1 for _, person, judge in rows if person == judge), len(rows)),
            "kappa": cohens_kappa([(person, judge) for _, person, judge in rows]),
            "catch_rate": share_of(caught, len(fails)), "catch_rate_ci": wilson(caught, len(fails)),
            "pass_rate": share_of(kept, len(passes)), "pass_rate_ci": wilson(kept, len(passes)),
            "disagreements": [{"draft_key": key, "person": person, "judge": judge} for key, person, judge in rows if person != judge]}


# ---- the labels file -----------------------------------------------------------------------------------------
def read_labels(path, root):
    """{"drafts": {...}, "labels": [...]}. A file that is not there yet is an empty one."""
    if not Path(path).is_file():
        return {"drafts": {}, "labels": []}
    document = read_json_file(path, root)
    if not isinstance(document, dict) or not isinstance(document.get("drafts"), dict) \
            or not isinstance(document.get("labels"), list):
        raise JudgeError('%s must be {"drafts": {...}, "labels": [...]}.' % shown(path, root))
    return document


def latest_labels(document, criteria_ids):
    """({(draft_key, criterion): the last row for it}, how many rows were left out). Left out: a criterion that is not
    in the rubric now, a draft whose text is not stored, a label that is neither pass nor fail."""
    latest, left_out = {}, 0
    for row in document["labels"]:
        usable = (isinstance(row, dict) and row.get("criterion") in criteria_ids and row.get("label") in VERDICTS
                  and row.get("draft_key") in document["drafts"])
        if usable:
            latest[(row["draft_key"], row["criterion"])] = row
        else:
            left_out += 1
    return latest, left_out


def find_draft(folder, name):
    name = Path(name).name
    for candidate in (name, name + ".md"):
        path = folder / "drafts" / candidate
        if path.is_file() and not path.is_symlink():
            return path
    return None


# ---- label ---------------------------------------------------------------------------------------------------
def command_label(args, words):
    if len(words) != 4:
        raise JudgeError("Say what you grade: python3 -m premarket judge label <day> <draft> <criterion> pass|fail "
                         "--by <name> [--note <why>]")
    day, draft_name, criterion, label = words
    config_file, root, out = locate(args)
    settings = read_settings(config_file, root)
    ids = [c["id"] for c in read_rubric(root / settings["rubric"], root)["criteria"]]
    if not args.by.strip():
        raise JudgeError("Say who grades: --by <name>. Nothing was recorded.")
    if criterion not in ids:
        raise JudgeError("%s is not a criterion of the rubric. The criteria are: %s. Nothing was recorded." % (
            criterion, ", ".join(ids)))
    if label not in VERDICTS:
        raise JudgeError("The grade is pass or fail. Nothing was recorded.")
    path = find_draft(out / need_day(day), draft_name)
    if path is None:
        raise JudgeError("There is no draft %s in %s. Nothing was recorded." % (draft_name, (out / day / "drafts").as_posix()))
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    key = "%s/%s@%s" % (day, path.name, sha[:12])
    labels_file = root / settings["labels"]
    document = read_labels(labels_file, root)
    document["drafts"].setdefault(key, {"day": day, "draft": path.name, "sha256": sha, "text": decode(data)})
    before = latest_labels(document, {criterion})[0].get((key, criterion))
    row = {"draft_key": key, "criterion": criterion, "label": label, "by": args.by.strip(),
           "at": iso_z(datetime.now(timezone.utc)), "note": args.note}
    document["labels"].append(row)
    labels_file.parent.mkdir(parents=True, exist_ok=True)
    write_text(labels_file, json.dumps(document, indent=2, ensure_ascii=False) + "\n")
    print("Recorded: %s %s on %s by %s." % (criterion, label, key, row["by"]))
    if before and before["label"] != label:
        print("This replaces %s by %s (%s). The calibration uses the latest grade; the earlier one stays in the file." % (
            before["label"], before["by"], before["at"]))
    mine = [found["label"] for (_, name), found in latest_labels(document, {criterion})[0].items() if name == criterion]
    print("%s now has %s and %s. Calibration needs at least %d and %d for every criterion." % (
        criterion, counted(mine.count("fail"), "fail label"), counted(mine.count("pass"), "pass label"),
        settings["min_fail_labels"], settings["min_pass_labels"]))
    return 0


# ---- calibrate -----------------------------------------------------------------------------------------------
def rate_text(share, interval):
    return "n/a" if share is None else "%s (%s to %s)" % (percent(share), percent(interval[0]), percent(interval[1]))


def calibration_report(record):
    lines = ["Calibration of the AI judge: %s" % record["status"].upper().replace("_", " "), ""]
    if record["reason"]:
        lines += [record["reason"], ""]
    lines.append("Model %s, %s per draft. %s, overall agreement %s." % (
        record["model"], counted(record["runs"], "run"), counted(record["labelled_drafts"], "labelled draft"),
        percent(record["overall_agreement"])))
    lines.append("Bars: catch rate at least %s, pass rate at least %s, kappa at least %g, with at least %d fail and %d pass "
                 "labels per criterion. The brackets are 95%% intervals." % (
                     percent(record["min_catch_rate"]), percent(record["min_pass_rate"]), record["min_kappa"],
                     record["min_fail_labels"], record["min_pass_labels"]))
    for criterion in record["criteria"]:
        kappa = "n/a" if criterion["kappa"] is None else "%.2f" % criterion["kappa"]
        lines.append("  %-26s catches %s of %d fails; passes %s of %d passes; kappa %s; agreement %s" % (
            criterion["id"], rate_text(criterion["catch_rate"], criterion["catch_rate_ci"]), criterion["fail_labels"],
            rate_text(criterion["pass_rate"], criterion["pass_rate_ci"]), criterion["pass_labels"], kappa,
            percent(criterion["agreement"])))
    if record["unjudged"]:
        lines.append("Could not be graded, so left out: %s" % ", ".join(record["unjudged"]))
    if record["status"] != "calibrated":
        lines.append(SEED_ADVICE)
    return "\n".join(lines)


def command_calibrate(args, words):
    if words:
        raise JudgeError("calibrate takes no arguments: python3 -m premarket judge calibrate")
    config_file, root, out = locate(args)
    settings = read_settings(config_file, root)
    rubric = read_rubric(root / settings["rubric"], root)
    ids = [c["id"] for c in rubric["criteria"]]
    document = read_labels(root / settings["labels"], root)
    latest, left_out = latest_labels(document, set(ids))
    keys = sorted({key for key, _ in latest})
    if not keys:
        raise JudgeError("There are no labels yet. A person grades drafts with `judge label`, then runs `judge calibrate`.")
    if left_out:
        print("Not used: %s (a criterion that is not in the rubric, a draft with no stored text, or a grade that is "
              "not pass or fail)." % counted(left_out, "label row"))
    items = [{"name": key, "sha256": document["drafts"][key].get("sha256", ""), "text": str(document["drafts"][key].get("text", ""))}
             for key in keys]
    ask = make_asker(settings, root)
    announce(settings, items, "Calibrating on")
    drafts, calls = grade_drafts(items, settings, rubric, ask)
    graded = {draft["name"]: {result["id"]: result["verdict"] for result in draft["results"]}
              for draft in drafts if draft["status"] == "graded"}
    if not graded:
        raise JudgeError("The judge could not grade any labelled draft (%s, none gave a grade; nothing was written). %s" % (
            counted(len(calls), "call"), first_error(drafts)))
    criteria = []
    for criterion_id in ids:
        rows = [(key, row["label"], graded[key][criterion_id]) for (key, found), row in sorted(latest.items())
                if found == criterion_id and key in graded]
        criteria.append(dict(id=criterion_id, **measures_of(rows)))
    total = sum(c["n"] for c in criteria)
    matches = sum(c["n"] - len(c["disagreements"]) for c in criteria)
    record = dict(measured_with(settings, rubric), checked_at=iso_z(datetime.now(timezone.utc)),
                  rubric_version=rubric["version"], labelled_drafts=len({key for key, _ in latest if key in graded}),
                  min_fail_labels=settings["min_fail_labels"], min_pass_labels=settings["min_pass_labels"],
                  min_catch_rate=settings["min_catch_rate"], min_pass_rate=settings["min_pass_rate"],
                  min_kappa=settings["min_kappa"],
                  overall_agreement=round(matches / total, 4) if total else None, criteria=criteria,
                  unjudged=[draft["name"] for draft in drafts if draft["status"] != "graded"], usage=usage_of(calls))
    record["status"], record["reason"], _ = calibration_status(record, settings, rubric)
    out.mkdir(parents=True, exist_ok=True)
    write_text(out / CALIBRATION_FILE, json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    print(calibration_report(record))
    print("Written: %s" % (out / CALIBRATION_FILE).as_posix())
    return 0 if record["status"] == "calibrated" else 1
