import re
import pandas as pd
from rdflib import Graph, Namespace, Literal
from rdflib import RDF, RDFS, XSD

INPUT_FILE     = "filtered_oura.csv"
PARTICIPANT_ID = "SUB7"
OUTPUT_TTL     = "heartrate.ttl"

DEVICE         = "OuraRing"        
DEVICE_MODEL   = "Oura 4"         
WEAR_LOCATION  = "Finger"


name_space = "http://www.semanticweb.org/user/ontologies/2026/10/bio"
pfs = {
    "bio":   Namespace(f"{name_space}/"),
    "bio-r": Namespace(f"{name_space}/resource#"),
    "sosa":  Namespace("http://www.w3.org/ns/sosa/"),
    "unit":  Namespace("http://qudt.org/vocab/unit/"),                  # QUDT units
    "quantitykind": Namespace("http://qudt.org/vocab/quantitykind/"),   # QUDT quantity kinds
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


def point_in_time(te, key, ts):
    """TemporalExtent contains PointInTime, which hasValue xsd:dateTime (UTC)."""
    pit = name("PointInTime", key)
    triplify(te, a, t("TemporalExtent"))
    triplify(te, t("contains"), pit)
    triplify(pit, a, t("PointInTime"))
    triplify(pit, t("hasValue"),
             Literal(ts.strftime("%Y-%m-%dT%H:%M:%SZ"), datatype=XSD.dateTime))


def add_result(obs, key, value, unit_code, kind):
    """Observation hasResult Result hasQuantity Quantity hasQuantityValue QuantityValue.
    unit_code and kind are QUDT names, e.g. "BEAT-PER-MIN" -> unit:BEAT-PER-MIN."""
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
df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, format="ISO8601")   
df = df.dropna(subset=["bpm"])
df = df.drop_duplicates(subset=["timestamp", "bpm"]).sort_values("timestamp").reset_index(drop=True)


df["key"] = PARTICIPANT_ID + "_HeartRate_" + df["timestamp"].dt.strftime("%Y-%m-%dT%H-%M-%S")
dup = df.groupby("key").cumcount()
df.loc[dup > 0, "key"] = df.loc[dup > 0, "key"] + "_" + (dup[dup > 0] + 1).astype(str)

pid      = PARTICIPANT_ID
actor    = name("Actor", pid)
device   = name("Wearable", pid, DEVICE)
location = name("Location", WEAR_LOCATION)
sensor   = name("Sensor", pid, DEVICE, "PPG")
hr       = name("PhysiologicalMeasure", "HeartRate")
bpm      = unit["BEAT-PER-MIN"]            # QUDT unit: beats per minute
kind     = qkind["HeartRate"]              # QUDT quantity kind: heart rate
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
triplify(device, t("hasModel"), Literal(DEVICE_MODEL, datatype=XSD.string))
triplify(device, t("isLocated"), location)
triplify(device, t("hosts"), sensor)
triplify(location, a, t("Location"))
triplify(sensor, a, t("Sensor"))
triplify(hr, a, t("HeartRate"))
triplify(bpm, a, t("Unit"))
triplify(kind, a, t("QuantityKind"))


for _, row in df.iterrows():
    key = row["key"]
    obs, te = name("Observation", key), name("TemporalExtent", key)

    triplify(obs, a, t("Observation"))
    triplify(obs, RDFS.label, Literal(
        f"{pid} heart rate {row['bpm']:g} bpm at {row['timestamp']:%Y-%m-%d %H:%M:%S} UTC"))
    triplify(sensor, t("madeObservation"), obs)
    triplify(device, t("madeObservation"), obs)     
    triplify(obs, t("hasFeatureOfInterest"), actor)
    triplify(obs, t("observedProperty"), hr)
    triplify(obs, t("hasTemporalExtent"), te)
    point_in_time(te, key, row["timestamp"])
    add_result(obs, key, row["bpm"], "BEAT-PER-MIN", "HeartRate")


for child, parent in [("HeartRate", "PhysiologicalMeasure"),
                      ("PhysiologicalMeasure", "ObservableProperty"),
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

print(f"{len(df):,} readings, {len(graph):,} triples -> {OUTPUT_TTL}")