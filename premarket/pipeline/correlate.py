"""Candidate threads: flags that may share one cause (step 9 support).

Code only proposes. The agent decides, in findings.json, which threads are real.

The joins are on IDs, and on nothing else. config/dictionary.json says which columns of which files name the same
thing: a stock (its RIC, or its account number), a market, an engine, an instruction (its Jira ticket), a broker (its
bank name, or its clearing code), an alpha, a region. An item gets the IDs of the rows it cites, read through the
dictionary. No free text is parsed: the only names that are taken apart are the alert names the dictionary says how to
read (the market a feed alert starts with, the engine or alpha a name is, the broker it ends with).

An item is considered when it is a discrepancy, missing_evidence or technical_failure, when it needs agent review, or when
it is an open incident. Two items are linked when config/dependencies.json has an edge between their checks (in either
direction) and they share that edge's ID. A thread is a group of linked items with at least two members. Every item keeps
its own sources: a thread lists, for each member, the rows it cites.

A join never multiplies rows. An ID that cannot be tied to exactly one thing is not joined on. It becomes a missing
mapping, with state missing_evidence and words that say which rows disagree (`Ids.problems`, `missing_mappings`):
  - a RIC tied to two account numbers, or an account number to two RICs;
  - a bank, an engine or a market that has two rows where one is expected;
  - an ID on a cited row that nothing maps: a market with no session, an account with no RIC, a clearing code the
    crosswalk does not list, a broker with no clearing code.
"""
from __future__ import annotations

from premarket.core.states import MISSING_EVIDENCE, MUST_EXPLAIN_STATES
from premarket.core.textutil import and_list

JOINS = ("market", "region", "engine", "alpha", "stock", "broker", "instruction", "change")


class Ids:
    """What the IDs of one run mean: the dictionary's column links, and the ties the files themselves hold."""

    def __init__(self, dictionary, ctx):
        self.links = {}          # (file, column) -> [link dicts]
        self.engine_markets = {}   # engine id -> the markets its row lists
        self.ric_to_account = {}
        self.account_to_ric = {}
        self.bank_to_code = {}
        self.code_to_bank = {}
        self.known = {kind: set() for kind in JOINS}
        self.market_regions = {mic: m.region for mic, m in ctx.markets.items() if m.region}
        self.suffix_to_mic = dict(ctx.config.get("ric_suffix_to_exchange", {}))
        self.problems = []       # missing mappings and duplicates: {kind, id, state, text, evidence}
        self._seen = set()
        self._ctx = ctx
        self._tables = {}
        for name, body in dictionary.get("files", {}).items():
            for column, spec in body.get("columns", {}).items():
                if spec.get("ids"):
                    self.links[(name, column)] = spec["ids"]
        self._read_ties(dictionary)
        self._read_engines()
        self._read_known()
        self._read_cardinality()

    # ---- building the maps ---------------------------------------------------------------------------------
    def table(self, name):
        """The table of a file this run has, or None. A file that cannot be read has no IDs to join on: its own check says why."""
        if name not in self._tables:
            try:
                self._tables[name] = self._ctx.optional_table(name)
            except Exception:  # noqa: BLE001 - one broken file must not stop the joins, and its check reports it
                self._tables[name] = None
        return self._tables[name]

    def tables(self):
        """(file name, table) for every dictionary file this run has and can read."""
        for name in sorted({name for name, _ in self.links}):
            table = self.table(name)
            if table is not None:
                yield name, table

    def columns_of(self, name, kind, key):
        return [column for (file, column), links in self.links.items()
                if file == name and any(link["kind"] == kind and link["key"] == key for link in links)]

    def add_problem(self, kind, value, text, evidence):
        if (kind, value) in self._seen:
            return
        self._seen.add((kind, value))
        self.problems.append({"kind": kind, "id": value, "state": MISSING_EVIDENCE,
                              "text": text, "evidence": evidence})

    def _read_ties(self, dictionary):
        """RIC <-> account number from the rows that hold both, and bank <-> clearing code from the crosswalk."""
        rics, accounts = {}, {}
        for name, table in self.tables():
            ric_columns = self.columns_of(name, "stock", "ric")
            account_columns = self.columns_of(name, "stock", "account")
            if not ric_columns or not account_columns:
                continue
            for row in table:
                ric, account = row.get(ric_columns[0]), row.get(account_columns[0])
                if ric is None or account is None:
                    continue
                rics.setdefault(ric, {}).setdefault(account, []).append(row.evidence(ric_columns[0], account_columns[0]))
                accounts.setdefault(account, {}).setdefault(ric, []).append(row.evidence(ric_columns[0], account_columns[0]))
        for ric, tied in rics.items():
            if len(tied) > 1:
                refs = [ref for found in tied.values() for ref in found][:6]
                self.add_problem("stock", ric, "The RIC %s is tied to more than one account number (%s), so nothing is joined on "
                                 "it. Fix the files, then run again." % (ric, ", ".join(sorted(tied))), refs)
            else:
                self.ric_to_account[ric] = next(iter(tied))
        for account, tied in accounts.items():
            if len(tied) > 1:
                refs = [ref for found in tied.values() for ref in found][:6]
                self.add_problem("stock", account, "The account number %s is tied to more than one RIC (%s), so nothing is joined "
                                 "on it. Fix the files, then run again." % (account, ", ".join(sorted(tied))), refs)
            else:
                self.account_to_ric[account] = next(iter(tied))
        seen_banks, seen_codes = set(), set()
        for row in dictionary.get("crosswalks", {}).get("broker", []):
            bank, code = row.get("bank"), row.get("clearing_code")
            if bank in seen_banks or (code is not None and code in seen_codes):
                self.add_problem("broker", bank if bank in seen_banks else code,
                                 "The broker crosswalk in config/dictionary.json lists %s twice, so nothing is joined on it." % (
                                     bank if bank in seen_banks else code), [])
                continue
            seen_banks.add(bank)
            if code is None:
                continue
            seen_codes.add(code)
            self.bank_to_code[bank] = code
            self.code_to_bank[code] = bank

    def _read_engines(self):
        """The markets each engine serves, from the rows that hold both an engine id and a list of markets."""
        for name, table in self.tables():
            engine_columns = self.columns_of(name, "engine", "engine_id")
            market_columns = self.columns_of(name, "market", "mic")
            if not engine_columns or not market_columns or name == "alerts_check.csv":
                continue
            for row in table:
                engine, cell = row.get(engine_columns[0]), row.get(market_columns[0])
                if engine and cell:
                    link = next(link for link in self.links[(name, market_columns[0])] if link["kind"] == "market")
                    self.engine_markets.setdefault(engine, set()).update(values_of(link, cell))

    def _read_known(self):
        """The IDs that exist in the files, per kind, so that part of an alert name is an ID only when it is one."""
        for name, table in self.tables():
            for row in table:
                for column in table.header:
                    for link in self.links.get((name, column), ()):
                        if link.get("only_if_known"):
                            continue
                        for value in values_of(link, row.get(column)):
                            self.known[link["kind"]].add(value)
        self.known["market"] |= set(self.suffix_to_mic.values())
        self.known["broker"] |= set(self.bank_to_code)

    def _read_cardinality(self):
        """Where the dictionary expects one row per ID, two rows are a duplicate: the join is refused, not doubled."""
        for name, kind, key, what in (("iota_engines.csv", "engine", "engine_id", "engine"),
                                      ("borrow_check.csv", "broker", "bank", "bank")):
            table = self.table(name)
            if table is None:
                continue
            columns = self.columns_of(name, kind, key)
            if not columns:
                continue
            seen = {}
            for row in table:
                value = row.get(columns[0])
                if value is not None:
                    seen.setdefault(value, []).append(row)
            for value, rows in seen.items():
                if len(rows) > 1:
                    self.add_problem(kind, value, "%s has %d rows for the %s %s (lines %s), so nothing is joined on it. Fix the "
                                     "file, then run again." % (name, len(rows), what, value, and_list(r.line for r in rows)),
                                     [r.evidence(columns[0]) for r in rows])

    # ---- reading an ID out of a cell -----------------------------------------------------------------------
    def canonical(self, kind, key, value):
        """The one form an ID is joined in. A stock is its account number when the files tie its RIC to one, a broker is
        its bank name, a market, an engine, an alpha, a region or an instruction is the value itself."""
        if kind == "stock":
            if key == "ric":
                return self.ric_to_account.get(value, value)
            return value
        if kind == "broker" and key == "clearing_code":
            return self.code_to_bank.get(value, value)
        return value

    def refused(self, kind, key, value):
        """True when the files give this ID more than one meaning: it is never joined on."""
        if kind == "stock":
            return ("stock", value) in self._seen
        return (kind, value) in self._seen

    def ids_of_ref(self, ref):
        """{kind: set of IDs} for one cited row, read through the dictionary."""
        found = {}
        for column, cell in ref["fields"].items():
            links = self.links.get((ref["file"], column))
            if not links or not cell.strip():
                continue
            for link in links:
                for value in values_of(link, cell.strip()):
                    if link.get("only_if_known") and value not in self.known[link["kind"]]:
                        continue
                    if self.refused(link["kind"], link["key"], value):
                        continue
                    found.setdefault(link["kind"], set()).add(self.canonical(link["kind"], link["key"], value))
                    mic = self.market_of_ric(value) if (link["kind"], link["key"]) == ("stock", "ric") else None
                    if mic:
                        found.setdefault("market", set()).add(mic)
                    if link["kind"] == "engine":   # an engine is about the markets it serves
                        found.setdefault("market", set()).update(self.engine_markets.get(value, ()))
        return found

    def market_of_ric(self, ric):
        """The market a RIC's suffix names (AAPL.OQ is XNAS), by the table in config/thresholds.json, or None."""
        return self.suffix_to_mic.get(ric.rsplit(".", 1)[-1]) if "." in ric else None


def values_of(link, cell):
    """The IDs a cell holds, by the link's rule: the whole cell, each part of a list, or the part of a name before or after
    a mark. Nothing else is ever taken out of a cell."""
    if cell is None:
        return []
    rule = link.get("read", "whole")
    if rule == "whole":
        return [cell]
    if "split" in rule:
        return [part.strip() for part in cell.split(rule["split"]) if part.strip()]
    if "before" in rule:
        return [cell.split(rule["before"], 1)[0]] if rule["before"] in cell else []
    if "after_last" in rule:
        return [cell.rsplit(rule["after_last"], 1)[1].strip()] if rule["after_last"] in cell and cell.rsplit(rule["after_last"], 1)[1].strip() else []
    return []


def build_ids(dictionary, ctx):
    """The IDs of this run, from config/dictionary.json and the files the run holds."""
    return Ids(dictionary, ctx)


def is_considered(item):
    return item["state"] in MUST_EXPLAIN_STATES or bool(item["needs_agent_review"]) or bool(item.get("incident"))


def join_keys(item, ids):
    """{kind: set of IDs} for one item, from the rows it cites and from its own scope."""
    keys = {kind: set() for kind in JOINS}
    for ref in item["evidence"]:
        for kind, values in ids.ids_of_ref(ref).items():
            keys[kind] |= values
    scope = item["scope"]
    kind, value = scope["type"], scope["value"]
    if kind == "exchange" and value in ids.known["market"]:
        keys["market"].add(value)
    elif kind == "security":
        keys["stock"].add(ids.canonical("stock", "ric", value))
        if ids.market_of_ric(value):
            keys["market"].add(ids.market_of_ric(value))
    elif kind == "region" and value:
        keys["region"].add(value)
    if scope.get("region"):
        keys["region"].add(scope["region"])
    for mic in list(keys["market"]):   # a market belongs to its region
        if mic in ids.market_regions:
            keys["region"].add(ids.market_regions[mic])
    return keys


def sources_of(item):
    """The rows an item cites, as 'file:line', in order. Each member of a thread keeps its own."""
    seen, found = set(), []
    for ref in item["evidence"]:
        text = "%s:%d" % (ref["file"], ref["line"])
        if text not in seen:
            seen.add(text)
            found.append(text)
    return found


def find_threads(evidence, dependencies, ids):
    """The candidate threads for one evidence sheet: largest first, ids T1, T2, ..."""
    items = [item for check in evidence["checks"] for item in check["items"] if is_considered(item)]
    keys = {item["item_id"]: join_keys(item, ids) for item in items}
    by_check = {}
    for item in items:
        by_check.setdefault(item["check_id"], []).append(item)
    links = []  # (item a, item b, edge, shared value)
    linked = set()
    for edge in dependencies.get("edges", []):
        if edge["upstream"] == edge["downstream"]:
            continue  # an edge joins two different checks; items of one check are never linked to each other
        for upstream in by_check.get(edge["upstream"], []):
            for downstream in by_check.get(edge["downstream"], []):
                shared = keys[upstream["item_id"]][edge["join"]] & keys[downstream["item_id"]][edge["join"]]
                pair = (upstream["item_id"], downstream["item_id"], edge["join"])
                if shared and pair not in linked:  # one link for a pair of items on one join, however many IDs match
                    linked.add(pair)
                    links.append((upstream["item_id"], downstream["item_id"], edge, sorted(shared)[0]))
    groups = connected_groups([item["item_id"] for item in items], links)
    order = {item["item_id"]: position for position, item in enumerate(items)}
    checks_of = {item["item_id"]: item["check_id"] for item in items}
    check_order = {check["check_id"]: position for position, check in enumerate(evidence["checks"])}
    by_id = {item["item_id"]: item for item in items}
    threads = []
    for members in groups:
        if len(members) < 2:
            continue
        members = sorted(members, key=order.get)
        used = [link for link in links if link[0] in members]
        top = most_common_join([(edge["join"], value) for _, _, edge, value in used])
        threads.append({
            "key": top[1], "join": top[0], "item_ids": members,
            "checks": sorted({checks_of[i] for i in members}, key=check_order.get),
            "edges_used": ["%s -> %s on %s %s: %s" % (a, b, edge["join"], value, edge["why"])
                           for a, b, edge, value in used],
            "sources": {item_id: sources_of(by_id[item_id]) for item_id in members},
        })
    threads.sort(key=lambda thread: (-len(thread["item_ids"]), order[thread["item_ids"][0]]))
    for number, thread in enumerate(threads, start=1):
        thread["thread_id"] = "T%d" % number
    return [{"thread_id": t["thread_id"], "key": t["key"], "join": t["join"], "item_ids": t["item_ids"],
             "checks": t["checks"], "edges_used": t["edges_used"], "sources": t["sources"]} for t in threads]


def missing_mappings(evidence, ids):
    """The IDs with no mapping, as code findings: [{kind, id, state, text, evidence}], state missing_evidence.

    Duplicates first (the join was refused), then the IDs on the rows the considered items cite that nothing maps."""
    found = list(ids.problems)
    taken = {(entry["kind"], entry["id"]) for entry in found}
    ctx = ids._ctx

    def add(kind, value, text, refs):
        if (kind, value) not in taken:
            taken.add((kind, value))
            found.append({"kind": kind, "id": value, "state": MISSING_EVIDENCE, "text": text, "evidence": refs})

    for bank in sorted(ids.known["broker"]):
        table = ids.table("borrow_check.csv")
        if table is None or bank in ids.bank_to_code:
            continue
        rows = [row for row in table if row.get("PrimeBrokerBankName") == bank]
        if rows:
            add("broker", bank, "%s has no clearing code in the broker crosswalk (config/dictionary.json), so a trade cleared "
                "through it cannot be joined to its borrow line." % bank, [rows[0].evidence("PrimeBrokerBankName")])
    for item in (item for check in evidence["checks"] for item in check["items"] if is_considered(item)):
        for ref in item["evidence"]:
            for column, cell in ref["fields"].items():
                for link in ids.links.get((ref["file"], column), ()):
                    for value in values_of(link, cell.strip() if cell else None):
                        if link.get("only_if_known") and value not in ids.known[link["kind"]]:
                            continue
                        text = unmapped_text(ids, link, value, ref, ctx)
                        if text:
                            add(link["kind"], value, text, [ref])
    return sorted(found, key=lambda entry: (entry["kind"], entry["id"]))


def unmapped_text(ids, link, value, ref, ctx):
    """A sentence saying what the ID is missing, or '' when it is mapped."""
    kind, key, where = link["kind"], link["key"], "%s line %d" % (ref["file"], ref["line"])
    if kind == "market" and ctx.markets_loaded and value not in ctx.markets:
        return "%s is named in %s, but trading_hours.csv has no session for it on %s." % (value, where, ctx.trading_date)
    if kind == "engine" and value not in ids.known["engine"]:
        return "The engine %s is named in %s, but iota_engines.csv has no row for it." % (value, where)
    if kind == "stock" and key == "ric" and value not in ids.ric_to_account:
        return "The RIC %s in %s has no account number in any file that holds both." % (value, where)
    if kind == "stock" and key == "account" and value not in ids.account_to_ric:
        return "The account number %s in %s has no RIC in any file that holds both." % (value, where)
    if kind == "broker" and key == "clearing_code" and value not in ids.code_to_bank:
        return "The clearing code %s in %s is not in the broker crosswalk (config/dictionary.json)." % (value, where)
    return ""


def connected_groups(ids, links):
    """Connected components, by union-find."""
    parent = {item_id: item_id for item_id in ids}

    def root(item_id):
        while parent[item_id] != item_id:
            parent[item_id] = parent[parent[item_id]]
            item_id = parent[item_id]
        return item_id

    for a, b, _, _ in links:
        parent[root(a)] = root(b)
    groups = {}
    for item_id in ids:
        groups.setdefault(root(item_id), []).append(item_id)
    return list(groups.values())


def most_common_join(pairs):
    """The (join, value) that links the most pairs; a tie goes to the first one seen."""
    counts = {}
    for pair in pairs:
        counts[pair] = counts.get(pair, 0) + 1
    return max(counts, key=lambda pair: (counts[pair], -list(counts).index(pair)))
