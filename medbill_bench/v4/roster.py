"""Which cases exist: the 20 pilot cases, 80 more public ones, and 50 held-out private ones.

A case is drawn from a seed, a family (families.py), the rules that are broken in it and the rules that only get a
look-alike. The public seed is below. The private seed is in dataset_v4_private/SEED, which git ignores, so nothing in the
repository tells which private cases exist or what is wrong in them. The same seed always gives the same files.
"""
import hashlib
import os
import secrets
from collections import Counter

from ..cms_lookup import BASE
from . import families
from .cases import all_cases
from .world import REF, SEQ, Case, Unfit

PUBLIC, PRIVATE = os.path.join(BASE, "dataset_v4"), os.path.join(BASE, "dataset_v4_private")
PUBLIC_SEED = "fairbill-v4-public-1"
RULES = ["V%02d" % i for i in range(1, 25)]
BUCKETS = ("clean", "1", "2", "3-5")
TARGET = {"public": dict(zip(BUCKETS, (33, 20, 27, 20))), "private": dict(zip(BUCKETS, (17, 10, 13, 10)))}
LITE = dict(zip(BUCKETS, (8, 7, 8, 7)))

R = lambda s: [frozenset("V" + r for r in c.split("+")) for c in s.split()]
# twin pairs: families that can show one rule alone, with a clean twin that differs in the deciding fact only
SINGLE = {"V01": ["emergency_out_of_network"], "V02": ["scheduled_surgery"], "V03": ["insured"], "V04": ["self_pay"], "V05": ["preventive"], "V06": ["refund"], "V07": ["consent_surgery"], "V08": ["charity_discount"], "V09": ["medicare_stay"], "V10": ["medicare_stay"],
          "V11": ["medicare_office"], "V12": ["medicare_office"], "V13": ["medicare_office"], "V14": ["medicare_office", "self_pay"], "V15": ["scheduled_surgery"], "V16": ["insured"], "V17": ["insured"], "V18": ["insured", "self_pay"], "V19": ["self_pay", "insured", "medicare_office"],
          "V20": ["self_pay"], "V21": ["insured", "self_pay"], "V22": ["self_pay"], "V23": ["emergency_out_of_network"], "V24": ["self_pay"]}
# problems that meet on the same bill, the same share or the same plan year
TWO = {
    "self_pay": R("21+24 19+24 20+24 14+24 18+24 21+22 19+22 20+22 14+22 18+22 21+04 22+04 19+04 20+04 14+04 18+04 14+20 18+21"),
    "insured": R("16+17 16+21 17+21 16+19 16+18 17+20 14+16 03+21 03+16 03+19 17+18 03+20 14+17 03+18 03+17 03+14"),
    "medicare_office": R("12+13 11+12 12+14 12+19 12+20 12+21 11+20 11+13 13+14 11+21"),
    "scheduled_surgery": R("02+15 02+21 02+19 15+21 02+20 02+14 15+20"),
    "emergency_out_of_network": R("01+23 17+23 21+23 01+16 18+23 19+23 20+23 14+23"),
    "consent_surgery": R("07+16 07+17 07+15 07+21 07+19 07+14 15+16"),
    "preventive": R("05+21 05+16 05+17 05+18"),
    "refund": R("06+16 06+17 06+21 06+20 06+18"),
    "charity_discount": R("08+21 08+19 08+20 08+14"),
    "medicare_stay": R("10+11 09+10 09+11 10+12 09+12 09+13 10+13 09+14"),
}
MANY = {
    "self_pay": R("19+21+24 20+21+24 14+20+24 18+21+24 19+20+22+04 21+22+04 14+19+21+24 18+19+22 19+20+21+24 14+18+22+04 18+19+20+21+24 18+20+24 14+22+04"),
    "insured": R("16+17+21 03+16+21 03+17+19 16+17+18 14+16+17 03+16+17 16+17+20+21 03+18+19+21 16+17+18+19 03+14+16+20 16+17+18+19+21 03+16+17+18"),
    "medicare_office": R("11+12+13 11+12+14 12+13+20 11+12+20+21 12+14+19 11+12+13+14 11+12+13+20+21 12+19+20 11+13+14"),
    "scheduled_surgery": R("02+15+21 02+15+19 02+15+20 02+14+15+21 02+15+19+20"),
    "emergency_out_of_network": R("01+16+23 17+21+23 17+18+23 01+21+23 17+19+20+23 01+16+18+23 14+17+23"),
    "consent_surgery": R("07+15+16 07+16+17 07+15+17 07+14+16+17 07+15+16+21 07+15+16+17+19 07+15+21"),
    "preventive": R("05+16+17 05+16+21 05+17+18 05+16+17+20"),
    "refund": R("06+16+17 06+17+21 06+16+17+19 06+16+18"),
    "charity_discount": R("08+19+21 08+14+20 08+14+19+21 08+20+21"),
    "medicare_stay": R("09+10+11 10+11+12 09+10+12 09+11+12 09+10+11+12 09+10+13+14 10+11+12+13+20 09+10+11+12+14"),
}
# look-alikes that can stand in a family. A clean case gets three to five of them, a case with problems up to two
LURES = {"self_pay": "V24 V04 V21 V19 V14 V20 V22 V18", "insured": "V16 V17 V03 V21 V19 V14 V20 V18", "medicare_office": "V11 V13 V14 V12 V20 V21 V19", "scheduled_surgery": "V02 V15 V21 V19 V20",
         "emergency_out_of_network": "V23 V17 V01 V21 V14 V18", "consent_surgery": "V07 V15 V16 V17 V14", "preventive": "V05 V16 V17 V21 V14 V20 V18", "refund": "V06 V16 V17 V21 V14 V20",
         "charity_discount": "V08 V21 V19 V14 V20", "medicare_stay": "V10 V09 V11 V14 V20 V21"}
MAIN = {"self_pay": ("V24", "V04"), "insured": ("V16",), "medicare_office": ("V11",), "scheduled_surgery": ("V02",), "emergency_out_of_network": ("V23",), "consent_surgery": ("V07",), "preventive": ("V05",), "refund": ("V06",), "charity_discount": ("V08",), "medicare_stay": ("V10",)}
CLASHES = R("04+24 01+17 12+13")      # look-alikes that cannot stand in one clean case

FIRST = """Abelard Adaeze Alarice Amabel Anselm Araminta Aurelio Beatrix Benedikt Calliope Caspian Celestine Clementine Corentin Cressida Dashiell Delphine Eamon Eleonora Elowen Emeric Esperanza Evander Fenella Florian
Genevieve Giacomo Gwendolyn Hadrian Henrietta Ignatius Indira Isolde Jacinta Joaquin Kaveri Leocadia Lorcan Lucasta Magdalena Marguerite Mateus Mirela Nadezhda Octavian Odalys Oriana Padraig Philippa Quentin Rafaela
Reinhold Rosamund Saoirse Seraphina Silvester Tamsin Thaddeus Umberto Valentina Vivienne Wilhelmina Xiomara Yevgenia Zenobia Zoltan""".split()
LAST = """Abernathy-Cole Akinwale Albescu Amberley Arceneaux Balakrishnan Banerjee-Holt Barrowclough Bellweather Boateng Cavendish Chaudhry Cieslak Corrigan-Vale Dalgaard Darrowby Delacroix-Ames Dimitriou Eisenhart Ekwueme
Fairweather Fitzalan Fontenot Galbraith-Lund Goossens Grimaldi Haverford Hoshino-Reed Ibarra-Quill Ivashko Jankowiak Kaltenbach Kirkbride Laskaris Lindholm-Ayer Macquarrie Malinowski-Hart Marchetti Mbeki-Rowe Moravec
Nakashima Northrup Obuya Oyelaran Pemberton Petrossian Quispe Rautenberg Rosencrantz Sandoval-Pike Schaumburg Silvestri Sorensen-Bly Stavropoulos Szymborski Thistlewood Tremblay-Osei Underhill Vandersteen Villaverde
Wainscott Warsame Wetherby Yarborough Zielinski""".split()
TOWN_A = """Alder Amber Ash Barrow Birch Black Bram Brindle Cinder Clover Copper Crane Dapple Drift Elder Ember Fallow Fern Flint Gable Glimmer Gorse Hazel Heather Heron Holly Juniper Kestrel Larch Linden Mallow Marl
Moss Nettle Osier Otter Pebble Pewter Quill Raven Rowan Rush Saffron Sedge Sorrel Sparrow Tansy Thorn Umber Wren Yarrow""".split()
TOWN_B = "beck bourne brae combe cote croft dale fell fold garth gate ham holt hurst lea mere moor rigg shaw stead thwaite wick wold".split()


SCREENED = set("""Adaeze Alarice Amabel Araminta Beatrix Calliope Celestine Clementine Cressida Delphine Eleonora Elowen Esperanza Fenella Genevieve Gwendolyn Henrietta Indira Isolde Jacinta Kaveri Leocadia Lucasta Magdalena
Marguerite Mirela Nadezhda Odalys Oriana Philippa Rafaela Rosamund Saoirse Seraphina Tamsin Valentina Vivienne Wilhelmina Xiomara Yevgenia Zenobia""".split())      # first names for the breast screening family


def draw(seed, label, k):
    return int.from_bytes(hashlib.sha256(("%s|%s" % (seed, label)).encode()).digest()[:8], "big") % k


def shuffled(seed, label, seq):
    return sorted(seq, key=lambda v: hashlib.sha256(("%s|%s|%s" % (seed, label, v)).encode()).digest())


def compatible(rules):
    return not any(c <= rules for c in CLASHES)


class Plan:
    """Draws the cases of one split. The rules and families used least so far go first, so each rule comes up often enough."""

    def __init__(self, seed, start=(), taken=()):
        self.seed, self.uses, self.combos, self.homes, self.slots = seed, Counter(start), Counter(), Counter(), []
        self.towns = [t for t in shuffled(seed, "towns", [a + b for a in TOWN_A for b in TOWN_B]) if t not in taken]
        self.people = [p for p in shuffled(seed, "people", [f + " " + l for f in FIRST for l in LAST]) if p not in taken]
        self.states = shuffled(seed, "states", [s for s in REF["ownership_by_state"] if s in set(REF["gpci_state"].values()) and "Proprietary" in REF["ownership_by_state"][s]
                                              and any(REF["ownership"][o] for o in REF["ownership_by_state"][s])])

    def add(self, home, err, lure, twin=None):
        self.uses.update(err)
        self.homes[home] += 1
        self.combos[home, err] += 1
        self.slots.append((home, frozenset(err), frozenset(lure), twin))

    def lures(self, home, err, label, count):
        options = [r for r in shuffled(self.seed, label, LURES[home].split()) if r not in err]
        out = set()
        for r in options:
            if len(out) < count and self.fits(home, err, out | {r}):
                out.add(r)
        return out

    def fits(self, home, err, lure):
        both = frozenset(err) | lure
        if {"V04", "V24"} <= both:
            return False
        if home in ("medicare_office", "medicare_stay") and {"V12", "V13"} <= both and not {"V12", "V13"} <= frozenset(err):
            return False
        if home == "emergency_out_of_network" and {"V01", "V17"} <= both:
            return False
        if home == "emergency_out_of_network" and frozenset(err) == {"V23"} and "V17" in lure:      # the full bill would also pass the yearly limit
            return False
        if home == "consent_surgery" and "V14" in lure and err & {"V19", "V21"}:
            return False
        if home == "preventive" and frozenset(err) == {"V05", "V21"} and lure:
            return False
        if home == "medicare_stay" and "V12" in lure:
            return False
        return True

    def singles(self, n):
        for _ in range(n):
            rule = min(RULES, key=lambda r: (self.uses[r], draw(self.seed, "single " + r, 10 ** 9)))
            home = min(SINGLE[rule], key=lambda h: (self.homes[h], draw(self.seed, "home " + rule + h, 10 ** 9)))
            label = "lure %d" % len(self.slots)
            self.add(home, frozenset({rule}), self.lures(home, {rule}, label, draw(self.seed, label, 3) if rule not in ("V12", "V05") else 0), twin=rule)

    def several(self, n, table):
        for _ in range(n):
            options = [(h, c) for h in table for c in table[h]]
            weight = lambda o: (self.combos[o], -sum(1 / (1 + self.uses[r]) ** 2 for r in o[1]) / len(o[1]) + .003 * self.homes[o[0]], draw(self.seed, "combo %s %s" % (o[0], sorted(o[1])), 10 ** 9))
            home, err = min(options, key=weight)
            label = "lure %d" % len(self.slots)
            self.add(home, err, self.lures(home, err, label, draw(self.seed, label, 3) if len(err) < 5 else 0))

    def clean(self, n):
        homes = shuffled(self.seed, "clean homes", list(FAMILIES))
        for i in range(n):
            home = homes[i % len(homes)]
            label = "lure %d" % len(self.slots)
            main = {MAIN[home][draw(self.seed, label + " main", len(MAIN[home]))]}
            rest = [r for r in shuffled(self.seed, label, LURES[home].split()) if r not in main]
            for r in rest:
                if len(main) < 3 + draw(self.seed, label + " count", 3) and compatible(frozenset(main | {r})) and self.fits(home, frozenset(), main | {r}):
                    main.add(r)
            self.add(home, frozenset(), main)

    def names(self):
        """[(patient, four towns)] in slot order, every name used once."""
        people, out = list(self.people), []
        for i, (home, *_) in enumerate(self.slots):
            p = next(p for p in people if home != "preventive" or p.split()[0] in SCREENED)
            people.remove(p)
            out.append((p, self.towns[4 * i:4 * i + 4]))
        return out

    def specs(self, first_id):
        """[(case_id, pair, is_error, case)]. pair is the pair of twins, or the case's own id when it has no twin."""
        out, groups = [], 0
        ids = iter(shuffled(self.seed, "ids", ["FB4-%03d" % (first_id + i) for i in range(len(self.slots) + sum(1 for s in self.slots if s[3]))]))
        given = self.names()
        for i, (home, err, lure, twin) in enumerate(self.slots):
            if twin:
                groups += 1
            state = self.states[i % len(self.states)]
            local = shuffled(self.seed, "locality", [k for k, s in REF["gpci_state"].items() if s == state])
            cases = None
            for attempt in range(400):
                try:
                    names = lambda: {"patient": given[i][0], "towns": list(given[i][1])}
                    cases = [write(self.seed, "%d %s" % (i, home), home, e, l, twin, names(), attempt, state, local[i % len(local)]) for e, l in ([(err, lure)] + ([(frozenset(), lure | err)] if twin else []))]
                    break
                except Unfit as e:
                    why = e
            if cases is None:
                raise SystemExit("no numbers fit case %d of this seed (%s %s %s): %s" % (i, home, sorted(err), sorted(lure), why))
            for c, e in zip(cases, (bool(err), False)):
                cid = next(ids)
                out.append((cid, "P%02d" % groups if twin else cid, e, c))
        return sorted(out, key=lambda c: c[0])


FAMILIES = families.FAMILIES


def write(seed, key, home, err, lure, twin, names, attempt, state, locality):
    x = Case(seed, key, err, lure, twin, names, attempt)
    x.state, x.locality = state, locality
    return x.finish(FAMILIES[home](x))


def fill(plan, split, pilot):
    want = Counter(TARGET[split])
    want.subtract(pilot)
    plan.singles(want["1"])
    plan.several(want["3-5"], MANY)
    plan.several(want["2"], TWO)
    plan.clean(want["clean"] - want["1"])       # every single-problem case brings its own clean twin
    return plan


def public_plan():
    return fill(Plan(PUBLIC_SEED, start=RULES[:10]), "public", {"clean": 10, "1": 10})


def public_specs():
    return sorted(all_cases() + public_plan().specs(21), key=lambda c: c[0])


def private_specs(seed):
    taken = {v for person, towns in public_plan().names() for v in (person, *towns)}
    return fill(Plan("private|" + seed, taken=taken), "private", {}).specs(101)


def read_seed(folder=PRIVATE):
    with open(os.path.join(folder, "SEED"), encoding="utf-8") as f:
        seed = f.read().strip()
    if len(seed) < 32:
        raise SystemExit("the private seed is too short")
    return seed


def make_seed(folder=PRIVATE):
    """A new random seed, never overwriting one that exists."""
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "SEED"), "x", encoding="utf-8") as f:
        f.write(secrets.token_hex(32) + "\n")


def is_private(ds):
    return os.path.exists(os.path.join(ds, "SEED"))


def specs_for(ds):
    """The cases a dataset folder must hold. A folder with a SEED file is a private set."""
    return private_specs(read_seed(ds)) if is_private(ds) else public_specs()
