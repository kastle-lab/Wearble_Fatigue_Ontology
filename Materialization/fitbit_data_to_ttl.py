import re
import pandas as pd
from rdflib import Graph, Namespace, Literal
from rdflib import RDF, RDFS, XSD

INPUT_FILE     = "filtered_sleep.csv"
PARTICIPANT_ID = "SUB7"
OUTPUT_TTL     = "fitbit_sleep.ttl"

DEVICE_MODEL  = "FitbitAir"
WEAR_LOCATION = "Wrist"

STAGE = {
    "deep": "DeepSleep", "light": "Light", "rem": "Rem",
}


name_space = "http://www.semanticweb.org/user/ontologies/2026/10/bio"
pfs = {
    "bio":   Namespace(f"{name_space}/"),
    "bio-r": Namespace(f"{name_space}/resource#"),
    "sosa":  Namespace("http://www.w3.org/ns/sosa/"),
    "unit":  Namespace("http://qudt.org/vocab/unit/"),           
    "quantitykind": Namespace("http://qudt.org/vocab/quantitykind/"), 
    "rdf": RDF, "rdfs": RDFS, "xsd": XSD,
}
graph = Graph()
for prefix, ns in pfs.items():
    graph.bind(prefix, ns)
a, bio, r = RDF.type, pfs["bio"], pfs["bio-r"]
sosa, unit, qkind = pfs["sosa"], pfs["unit"], pfs["quantitykind"]

SOSA_TERMS = {
    "Observation", "FeatureOfInterest", "ObservableProperty", "Sensor", "Platform", "Result",
    "madeObservation", "observedProperty", "hasFeatureOfInterest", "hasResult", "hosts",
}


def t(term):
    """Schema term in the right namespace: sosa:Observation, bio:Wearable, ..."""
    return sosa[term] if term in SOSA_TERMS else bio[term]


def triplify(s, p, o):
    """Add one triple; s, p, o are rdflib terms."""
    try:
        graph.add((s, p, o))
    except Exception as e:
        print(f"Error adding triple ({s}, {p}, {o}): {e}")


def name(kind, *parts):
    """bio-r:Type.Name, e.g. name('Actor', 'SUB7') -> bio-r:Actor.SUB7"""
    clean = "_".join(re.sub(r"[^A-Za-z0-9\-]", "_", str(p).strip()) for p in parts)
    return r[f"{kind}.{clean}"]


def to_utc(local_time, offset):
    """Combine a local timestamp with its UTC offset ('-05:00', '-0500', or minutes/seconds)."""
    ts = pd.Timestamp(local_time)
    if ts.tzinfo is not None:
        return ts.tz_convert("UTC")
    off = str(offset).strip()
    m = re.fullmatch(r"([+-])(\d{1,2}):?(\d{2})", off)
    if m:
        sign = 1 if m.group(1) == "+" else -1
        minutes = sign * (int(m.group(2)) * 60 + int(m.group(3)))
    else:
        num = float(off)
        minutes = num / 60 if abs(num) > 24 * 60 else num     # seconds or minutes
    return (ts - pd.Timedelta(minutes=minutes)).tz_localize("UTC")



def point_in_time(node, ts):
    """PointInTime hasValue xsd:dateTime (UTC)."""
    triplify(node, a, t("PointInTime"))
    triplify(node, t("hasValue"),
             Literal(ts.strftime("%Y-%m-%dT%H:%M:%SZ"), datatype=XSD.dateTime))


def time_interval(te, key, start, end):
    """TemporalExtent contains TimeInterval, which startsFrom / endsAt a PointInTime."""
    interval = name("TimeInterval", key)
    t_start  = name("PointInTime", key, "Start")
    t_end    = name("PointInTime", key, "End")

    triplify(te, a, t("TemporalExtent"))
    triplify(te, t("contains"), interval)
    triplify(interval, a, t("TimeInterval"))
    triplify(interval, t("startsFrom"), t_start)
    triplify(interval, t("endsAt"), t_end)
    point_in_time(t_start, start)
    point_in_time(t_end, end)


def add_result(obs, key, value, unit_code, kind):
    """Observation hasResult Result hasQuantity Quantity hasQuantityValue QuantityValue.
    unit_code and kind are QUDT names, e.g. "SEC" -> unit:SEC, "Time" -> quantitykind:Time."""
    result, qty, qv = name("Result", key), name("Quantity", key), name("QuantityValue", key)
    triplify(obs, t("hasResult"), result)
    triplify(result, a, t("Result"))
    triplify(result, t("hasQuantity"), qty)
    triplify(qty, a, t("Quantity"))
    triplify(qty, t("hasQuantityKind"), qkind[kind])
    triplify(qty, t("hasQuantityValue"), qv)
    triplify(qv, a, t("QuantityValue"))
    triplify(qv, t("hasNumericValue"), Literal(float(value), datatype=XSD.double))
    triplify(qv, t("hasUnit"), unit[unit_code])


df = pd.read_csv(INPUT_FILE, sep=None, engine="python")        
df.columns = [c.strip().lower() for c in df.columns]


if "sleep_stage_last_updated" in df.columns:
    df = df.sort_values("sleep_stage_last_updated").drop_duplicates("sleep_stage_id", keep="last")

df["start"] = [to_utc(t, o) for t, o in zip(df["sleep_stage_start"], df["start_utc_offset"])]
df["end"]   = [to_utc(t, o) for t, o in zip(df["sleep_stage_end"], df["end_utc_offset"])]
df["stage"] = df["sleep_stage_type"].astype(str).str.strip().str.lower().map(STAGE)

unmapped = df[df["stage"].isna()]["sleep_stage_type"].value_counts()
if len(unmapped):
    print("Skipping unmapped stage types (add them to STAGE if needed):")
    print(unmapped.to_string())
df = df.dropna(subset=["stage"]).sort_values("start").reset_index(drop=True)


df["night"] = df.groupby("sleep_id")["sleep_stage_start"].transform(
    lambda t: pd.to_datetime(t).min().strftime("%Y-%m-%d"))
df["order"] = df.groupby("sleep_id").cumcount() + 1


first = df.groupby("sleep_id")["start"].min().sort_values()
nights = df.drop_duplicates("sleep_id").set_index("sleep_id")["night"].loc[first.index]
rank = nights.groupby(nights).cumcount() + 1
suffix = {sid: ("" if k == 1 else f"_{k}") for sid, k in rank.items()}
df["night"] = df["night"] + df["sleep_id"].map(suffix)

model = DEVICE_MODEL or str(df["data_source"].mode().iat[0])


pid      = PARTICIPANT_ID
actor    = name("Actor", pid)
device   = name("Wearable", pid, "Fitbit")
location = name("Location", WEAR_LOCATION)
sensor   = name("Sensor", pid, "Fitbit", "Sleep")
ident    = name("Identifier", pid)
id_type  = name("IDType", "ParticipantID")

triplify(actor, a, t("Actor"))
triplify(actor, RDFS.label, Literal(pid))

triplify(actor, t("hasIdentifier"), ident)
triplify(ident, a, t("Identifier"))
triplify(ident, t("identifierAsText"), Literal(pid, datatype=XSD.string))
triplify(ident, t("hasIdentifierType"), id_type)
triplify(id_type, a, t("IDType"))
triplify(id_type, RDFS.label, Literal("study participant ID"))
triplify(actor, t("wears"), device)
triplify(device, a, t("Wearable"))
triplify(device, t("hasModel"), Literal(model, datatype=XSD.string))
triplify(device, t("isLocated"), location)
triplify(device, t("hosts"), sensor)
triplify(location, a, t("Location"))
triplify(sensor, a, t("Sensor"))
triplify(unit["SEC"], a, t("Unit"))                  
triplify(qkind["Time"], a, t("QuantityKind"))        
for cls in set(df["stage"]):
    triplify(name("SleepStage", cls), a, t(cls))


for _, row in df.iterrows():
    key = f"{pid}_Sleep_{row['night']}_{row['order']:02d}_{row['stage']}"
    obs, te = name("Observation", key), name("TemporalExtent", key)
    seconds = (row["end"] - row["start"]).total_seconds()

    triplify(obs, a, t("Observation"))
    triplify(obs, RDFS.label, Literal(
        f"{pid} in {row['stage']}, {row['start']:%H:%M}-{row['end']:%H:%M} UTC "
        f"(segment {row['order']} of the sleep that started on {row['night']})"))
    triplify(sensor, t("madeObservation"), obs)
    triplify(device, t("madeObservation"), obs)      
    triplify(obs, t("hasFeatureOfInterest"), actor)
    triplify(obs, t("observedProperty"), name("SleepStage", row["stage"]))
    triplify(obs, t("hasTemporalExtent"), te)
    time_interval(te, key, row["start"], row["end"])
    add_result(obs, key, seconds, "SEC", "Time")
    triplify(name("Quantity", key), RDFS.label,
             Literal(f"duration of {row['stage']}: {seconds:g} seconds ({seconds / 60:g} minutes)"))


    night = name("ObservationCollection", pid, "Sleep", row["night"])
    triplify(night, a, t("ObservationCollection"))
    triplify(night, RDFS.label, Literal(f"{pid} sleep that started on {row['night']}"))
    triplify(night, t("hasMember"), obs)


for child, parent in [("DeepSleep", "SleepStage"), ("Light", "SleepStage"), ("Rem", "SleepStage"),
                      ("Awake", "SleepStage"), ("SleepStage", "SleepMeasure"),
                      ("SleepMeasure", "ObservableProperty"),
                      ("TimeInterval", "ComplexTemporalExtent"),
                      ("PointInTime", "ComplexTemporalExtent"),
                      ("Sensor", "Agent"), ("Actor", "Agent"), ("Wearable", "Platform"),
                      ("Platform", "Agent")]:
    for s in list(graph.subjects(a, t(child))):
        graph.add((s, a, t(parent)))


def plain(match):
    v = float(match.group(1))
    text = repr(v) if "e" not in repr(v) else f"{v:f}"
    return f'"{text}"^^xsd:double'


ttl = graph.serialize(format="turtle")
ttl = re.sub(r'(?<![\w".:])(-?\d+(?:\.\d+)?[eE][+-]?\d+)(?![\w"])', plain, ttl)
with open(OUTPUT_TTL, "w", encoding="utf-8") as f:
    f.write(ttl)
print(f"{len(df):,} stages in {df['night'].nunique()} sleep(s), model '{model}', "
      f"{len(graph):,} triples -> {OUTPUT_TTL}")
print(df["stage"].value_counts().to_string())