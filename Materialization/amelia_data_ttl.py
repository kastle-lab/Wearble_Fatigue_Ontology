import re
import pandas as pd
from rdflib import Graph, Namespace, Literal
from rdflib import RDF, RDFS, XSD
import os

INPUT_CSV        = "bio_dataset_new.csv"
SURVEY_INFO_CSV  = "survey_info.csv"    
OUTPUT_TTL       = "bio_data.ttl"


name_space = "http://www.semanticweb.org/user/ontologies/2026/10/bio"
pfs = {
    "bio":   Namespace(f"{name_space}/"),
    "bio-r": Namespace(f"{name_space}/resource#"),
    "sosa":  Namespace("http://www.w3.org/ns/sosa/"),
    "unit":  Namespace("http://qudt.org/vocab/unit/"),                  # QUDT units
    "quantitykind": Namespace("http://qudt.org/vocab/quantitykind/"),   # QUDT quantity kinds
    "rdf":   RDF,
    "rdfs":  RDFS,
    "xsd":   XSD,
}


def init_kg(prefixes=pfs):
    kg = Graph()
    for prefix in prefixes:
        kg.bind(prefix, prefixes[prefix])
    return kg


graph = init_kg()
a   = RDF.type
bio = pfs["bio"]
r   = pfs["bio-r"]
sosa = pfs["sosa"]
unit, qkind = pfs["unit"], pfs["quantitykind"]

SOSA_TERMS = {
    "Observation", "FeatureOfInterest", "ObservableProperty", "Sensor", "Platform", "Result",
    "madeObservation", "observedProperty", "hasFeatureOfInterest", "hasResult", "hosts",
}


def t(term):
    """Schema term in the right namespace: sosa:Observation, bio:Wearable, ..."""
    return sosa[term] if term in SOSA_TERMS else bio[term]


def triplify(s, p, o):
    try:
        graph.add((s, p, o))
    except Exception as e:
        print(f"Error adding triple ({s}, {p}, {o}): {e}")


def name(kind, *parts):
    clean = "_".join(re.sub(r"[^A-Za-z0-9\-]", "_", str(p).strip()) for p in parts)
    return r[f"{kind}.{clean}"]



# measure column -> (BIO class, QUDT unit, QUDT quantity kind)
PHYSIO_CLASS = {
    "Garmin_HeartRate":   ("HeartRate",            "BEAT-PER-MIN",   "HeartRate"),
    "Garmin_HRV":         ("HeartRateVariability", "MilliSEC",       "Time"),
    "Garmin_SpO2":        ("SpO2",                 "PERCENT",        "DimensionlessRatio"),
    "Garmin_Respiration": ("RespiratoryRate",      "BREATH-PER-MIN", "RespiratoryRate"),
    "Garmin_Stress":      ("Stress",               "UNITLESS",       "Dimensionless"),
}
SURVEY_UNIT = ("UNITLESS", "Dimensionless")      # survey scores have no unit
WEAR_LOCATION = name("Location", "Wrist")
DEVICE_MODEL = "Garmin Fenix7"         


SUBCLASS = {
    "HeartRate":             "PhysiologicalMeasure",
    "HeartRateVariability":  "PhysiologicalMeasure",
    "SpO2":                  "PhysiologicalMeasure",
    "RespiratoryRate":       "PhysiologicalMeasure",
    "Stress":                "PhysiologicalMeasure",
    "PhysiologicalMeasure":  "ObservableProperty",
    "PerformanceMeasure":    "ObservableProperty",
    "Response":              "Observation",
    "Fatigue":               "Cognitive",
    "Flow":                  "Cognitive",
    "Cognitive":             "Behavior",
    "Sensor":                "Agent",
    "Machine":               "Agent",
    "Actor":                 "Agent",
    "Wearable":              "Platform",
    "Platform":              "Agent",
    "ParticipantRole":       "Role",
    "ObserverRole":          "Role",
    "TimeInterval":          "ComplexTemporalExtent",
    "PointInTime":           "ComplexTemporalExtent",
}

RELATIONS = [
    ("hasItem",     "Survey",   "SurveyItem"),
    ("answers",     "Response", "SurveyItem"),
    ("takesSurvey", "Actor",    "Survey"),
    ("wears",       "Actor",    "Wearable"),
    ("performsRole", "Actor",   "Role"),
    ("hasIdentifier",     "Agent",      "Identifier"),
    ("hasIdentifierType", "Identifier", "IDType"),
    ("isLocated",   "Wearable", "Location"),
    ("contains",    "TemporalExtent", "ComplexTemporalExtent"),
    ("startsFrom",  "TimeInterval",   "PointInTime"),
    ("endsAt",      "TimeInterval",   "PointInTime"),
]

DISJOINT = [
    ("Survey",   "SurveyItem"),
    ("Response", "SurveyItem"),
    ("Actor",    "Survey"),
    ("Actor",    "Wearable"),
    ("Actor",    "Role"),
    ("Agent",    "Identifier"),
    ("Wearable", "Location"),
    ("TemporalExtent", "ComplexTemporalExtent"),
    ("TimeInterval", "PointInTime"),
]


def utc(value):
   
    return pd.to_datetime(value, utc=True, format="ISO8601")


def point_in_time(pit, value):
   
    triplify(pit, a, t("PointInTime"))
    triplify(pit, t("hasValue"),
             Literal(utc(value).strftime("%Y-%m-%dT%H:%M:%SZ"), datatype=XSD.dateTime))


def at_point(te, key, value):
    pit = name("PointInTime", key)
    triplify(te, a, t("TemporalExtent"))
    triplify(te, t("contains"), pit)
    point_in_time(pit, value)


def over_interval(te, window_id, start, end):
    interval = name("TimeInterval", window_id)
    t_start  = name("PointInTime", window_id, "Start")
    t_end    = name("PointInTime", window_id, "End")
    triplify(te, a, t("TemporalExtent"))
    triplify(te, t("contains"), interval)
    triplify(interval, a, t("TimeInterval"))
    triplify(interval, t("startsFrom"), t_start)
    triplify(interval, t("endsAt"), t_end)
    point_in_time(t_start, start)
    point_in_time(t_end, end)


def add_result(key, value, unit_code, kind):
    """Result -> hasQuantity -> Quantity -> hasQuantityValue -> QuantityValue (number + unit).
    unit_code and kind are QUDT names, e.g. "BEAT-PER-MIN" -> unit:BEAT-PER-MIN."""
    result = name("Result", key)
    qty    = name("Quantity", key)
    qvalue = name("QuantityValue", key)
    triplify(result, a, t("Result"))
    triplify(result, t("hasQuantity"), qty)
    triplify(qty, a, t("Quantity"))
    triplify(qty, t("hasQuantityKind"), qkind[kind])
    triplify(qkind[kind], a, t("QuantityKind"))
    triplify(qty, t("hasQuantityValue"), qvalue)
    triplify(qvalue, a, t("QuantityValue"))
    triplify(qvalue, t("hasNumericValue"), Literal(float(value), datatype=XSD.double))
    triplify(qvalue, t("hasUnit"), unit[unit_code])
    triplify(unit[unit_code], a, t("Unit"))
    return result


def apply_axioms(g):
    before = len(g)
    while True:
        size = len(g)
        for child, parent in SUBCLASS.items():
            for s in list(g.subjects(a, t(child))):
                g.add((s, a, t(parent)))
        for prop, dom, rng in RELATIONS:
            for s, o in list(g.subject_objects(t(prop))):
                if (o, a, t(rng)) in g:     
                    g.add((s, a, t(dom)))
                if (s, a, t(dom)) in g:    
                    g.add((o, a, t(rng)))
        if len(g) == size:
            break
    print(f"Axioms added {len(g) - before:,} inferred triples")

    problems = 0
    for c1, c2 in DISJOINT:
        for s in g.subjects(a, t(c1)):
            if (s, a, t(c2)) in g:
                print(f"DISJOINT violation: {s} is both {c1} and {c2}")
                problems += 1
    print("No violations." if problems == 0 else f"{problems} violation(s) found.")



triplify(WEAR_LOCATION, a, t("Location"))
triplify(WEAR_LOCATION, RDFS.label, Literal("wrist"))

ID_TYPE = name("IDType", "ParticipantID")
triplify(ID_TYPE, a, t("IDType"))
triplify(ID_TYPE, RDFS.label, Literal("study participant ID"))


df = pd.read_csv(INPUT_CSV).dropna(subset=["value"])
df = df[~df["measure"].astype(str).str.startswith("pvt_")].reset_index(drop=True)   


items = (df[df["record_type"] == "Response"][["survey_id", "item_id"]]
         .drop_duplicates().sort_values(["survey_id", "item_id"]))
if os.path.exists(SURVEY_INFO_CSV):
    info = pd.read_csv(SURVEY_INFO_CSV).fillna("")
else:
    info = items.assign(survey_name="", item_text="")[["survey_id", "survey_name", "item_id", "item_text"]]
    info.to_csv(SURVEY_INFO_CSV, index=False)
    print(f"Wrote template {SURVEY_INFO_CSV}: fill in survey_name and item_text, then rerun.")
SURVEY_NAME = {sid: n for sid, n in zip(info["survey_id"], info["survey_name"]) if str(n).strip()}
ITEM_TEXT   = {iid: x for iid, x in zip(info["item_id"], info["item_text"]) if str(x).strip()}


df["round_id"] = None
df["round_start"] = None
df["round_end"] = None
df["survey_no"] = None                     
is_resp = df["record_type"] == "Response"
for (pid, sess), grp in df[is_resp].groupby(["participant_id", "session_number"]):
    moments = sorted(utc(grp["time_utc"]).unique())           
    for k in range(0, len(moments), 2):
        start = moments[k]
        end = moments[k + 1] if k + 1 < len(moments) else None  
        rid = f"{str(pid).strip()}_S{sess}_R{k // 2 + 1}"
        times = utc(df.loc[grp.index, "time_utc"])
        in_round = (times == start) | ((times == end) if end is not None else False)
        idx = grp.index[in_round.values]
        df.loc[idx, "round_id"] = rid
        df.loc[idx, "round_start"] = start
        df.loc[idx, "round_end"] = end
        df.loc[idx, "survey_no"] = [1 if x == start else 2 for x in times[in_round.values]]


def make_key(row):
    pid = str(row["participant_id"]).strip()
    if row["record_type"] == "Reading":
        measure = str(row["measure"]).replace("Garmin_", "")
        return f"{pid}_{measure}_{utc(row['time_utc']):%Y-%m-%dT%H-%M-%S}"
    return f"{row['round_id']}_Survey{row['survey_no']}_{row['item_id']}"


df["key"] = df.apply(make_key, axis=1)
dup = df.groupby("key").cumcount()                      
df.loc[dup > 0, "key"] = df.loc[dup > 0, "key"] + "_" + (dup[dup > 0] + 1).astype(str)

for i, row in df.iterrows():
    pid      = str(row["participant_id"]).strip()
    key      = row["key"]
    actor    = name("Actor", pid)
    role     = name("ParticipantRole", pid)
    watch    = name("Wearable", pid, "GarminWatch")
    obs      = name("Observation", key)
    te       = name("TemporalExtent", key)

    triplify(actor, a, t("Actor"))
    triplify(actor, RDFS.label, Literal(pid))

    ident = name("Identifier", pid)
    triplify(actor, t("hasIdentifier"), ident)
    triplify(ident, a, t("Identifier"))
    triplify(ident, t("identifierAsText"), Literal(pid, datatype=XSD.string))
    triplify(ident, t("hasIdentifierType"), ID_TYPE)
    triplify(actor, t("performsRole"), role)
    triplify(role, a, t("ParticipantRole"))
    triplify(actor, t("wears"), watch)
    triplify(watch, a, t("Wearable"))
    triplify(watch, t("isLocated"), WEAR_LOCATION)
    triplify(watch, t("hasModel"), Literal(DEVICE_MODEL, datatype=XSD.string))

    # Every observation
    triplify(obs, a, t("Observation"))
    triplify(obs, t("hasFeatureOfInterest"), actor)
    triplify(obs, t("hasTemporalExtent"), te)

    if row["record_type"] == "Reading":
        if row["measure"] not in PHYSIO_CLASS:
            print("Skipping unmapped measure:", row["measure"])
            continue
        cls, unit_code, kind = PHYSIO_CLASS[row["measure"]]
        sensor = name("Sensor", pid, cls)             
        triplify(watch, t("hosts"), sensor)
        triplify(sensor, a, t("Sensor"))

        prop = name("PhysiologicalMeasure", cls)
        triplify(prop, a, t(cls))         
        triplify(obs, t("observedProperty"), prop)
        triplify(sensor, t("madeObservation"), obs)
        triplify(watch, t("madeObservation"), obs)      
        triplify(obs, t("hasResult"), add_result(key, row["value"], unit_code, kind))
        at_point(te, key, row["time_utc"])

    else: 
        item   = name("SurveyItem", row["item_id"])
        survey = name("Survey", row["survey_id"])
        prop   = name("ObservableProperty", row["item_id"])

        triplify(prop, a, t("ObservableProperty"))
        triplify(obs, t("observedProperty"), prop)
        triplify(obs, a, t("Response"))
        triplify(obs, t("answers"), item)
        triplify(obs, t("providedBy"), actor)
        triplify(actor, t("madeObservation"), obs)
        triplify(actor, t("takesSurvey"), survey)
        triplify(survey, a, t("Survey"))
        if row["survey_id"] in SURVEY_NAME:
            triplify(survey, t("hasSurveyName"), Literal(SURVEY_NAME[row["survey_id"]], datatype=XSD.string))
        triplify(survey, t("hasItem"), item)
        triplify(item, a, t("SurveyItem"))
        if row["item_id"] in ITEM_TEXT:
            triplify(item, t("hasItemText"), Literal(ITEM_TEXT[row["item_id"]], datatype=XSD.string))
        triplify(obs, t("hasResult"), add_result(key, row["value"], *SURVEY_UNIT))


        if pd.notna(row["round_end"]):
            over_interval(te, row["round_id"], row["round_start"], row["round_end"])
        else:                                  
            at_point(te, key, row["time_utc"])


FATIGUE_ITEM = "fatigue"
FATIGUE_THRESHOLD = 3       
FLOW_ITEM = "nasa_time_pressure"
FLOW_THRESHOLD = 4          


def add_state(pid, window, state, evidence, score):
    """Interpretation (informed by the answers) -> Behavior (Fatigue/Flow) exhibited by the actor."""
    interp   = name("Interpretation", pid, window, state)
    behavior = name(state, pid, window)
    triplify(interp, a, t("Interpretation"))
    triplify(interp, RDFS.comment, Literal(f"{state} inferred from survey score {score:.2f}"))
    for obs in evidence:
        triplify(obs, t("informs"), interp)         
    triplify(interp, t("informs"), behavior)          
    triplify(behavior, a, t(state))                      
    triplify(name("Actor", pid), t("exhibits"), behavior)


resp = df[df["record_type"] == "Response"].copy()
resp["obs"] = [name("Observation", k) for k in resp["key"]]
resp["window"] = resp["round_id"]

resp = resp[resp["survey_no"] == resp.groupby("window")["survey_no"].transform("max")]

for (pid, window), grp in resp.groupby(["participant_id", "window"]):
    pid = str(pid).strip()

    fat = grp[grp["item_id"] == FATIGUE_ITEM]
    if len(fat) and fat["value"].max() >= FATIGUE_THRESHOLD:
        add_state(pid, window, "Fatigue", fat["obs"], fat["value"].max())

    flow = grp[grp["item_id"] == FLOW_ITEM]
    if len(flow) and flow["value"].max() >= FLOW_THRESHOLD:
        add_state(pid, window, "Flow", flow["obs"], flow["value"].max())


apply_axioms(graph)



def plain(match):
    v = float(match.group(1))
    text = repr(v) if "e" not in repr(v) else f"{v:f}"
    return f'"{text}"^^xsd:double'


ttl = graph.serialize(format="turtle")
ttl = re.sub(r'(?<![\w".:])(-?\d+(?:\.\d+)?[eE][+-]?\d+)(?![\w"])', plain, ttl)
with open(OUTPUT_TTL, "w", encoding="utf-8") as f:
    f.write(ttl)
print(f"{len(graph):,} triples written to {OUTPUT_TTL}")