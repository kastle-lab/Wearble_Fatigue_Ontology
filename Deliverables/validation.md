# Validation

## Competency Question Name

**Competency Question:** " Which physiological measures did each wearable record?"

**Bridged Datasets:** Oura data, Google Fitbit, Amelia's data

**SPARQL Query:**

```sparql
PREFIX bio: <http://www.semanticweb.org/user/ontologies/2026/10/bio/>

SELECT DISTINCT ?model ?measure
WHERE {
  ?wearable a bio:Wearable ;
            bio:hasModel ?model ;
            bio:madeObservation ?obs .
  ?obs bio:observedProperty ?measure .
  ?measure a bio:PhysiologicalMeasure .
}
ORDER BY ?model ?measure
```

**Results:**

| model| measure              | 
| :------------:| :------------------: | 
| Garmin Fenix7| HeartRate            | 
| Garmin Fenix7| HeartRateVariability | 
| Garmin Fenix7| RespiratoryRate      |
| Garmin Fenix7| SpO2                 |
| Garmin Fenix7| Stress               |
| Oura 4| HeartRate            | 

## Competency Question Name

**Competency Question:** "In which unit is a given physiological measure recorded, for each wearable?"

**Bridged Datasets:** Oura data, Google Fitbit, Amelia's data

**SPARQL Query:**

```sparql
PREFIX bio:   <http://www.semanticweb.org/user/ontologies/2026/10/bio/>
PREFIX bio-r: <http://www.semanticweb.org/user/ontologies/2026/10/bio/resource#>

SELECT DISTINCT ?model ?unit
WHERE {
  ?wearable a bio:Wearable ;
            bio:hasModel ?model ;
            bio:madeObservation ?obs .
  ?obs bio:observedProperty bio-r:PhysiologicalMeasure.HeartRate ;
       bio:hasResult/bio:hasQuantity/bio:hasQuantityValue/bio:hasUnit ?unit .
}
ORDER BY ?model
```

**Results:**

|model| unit    |
|:----------:| :-------: |
|Garmin Fenix7|  Unit.BeatsPerMinute  |
|Oura 4| Unit.BeatsPerMinute  |


## Competency Question Name

**Competency Question:** "On which body location was each wearable worn?"

**Bridged Datasets:** Oura data, Google Fitbit, Amelia's data

**SPARQL Query:**

```sparql
PREFIX bio: <http://www.semanticweb.org/user/ontologies/2026/10/bio/>

SELECT DISTINCT ?model ?location
WHERE {
  ?wearable a bio:Wearable ;
            bio:hasModel ?model ;
            bio:isLocated ?location .
}
ORDER BY ?model
```

**Results:**

|model| location    |
|:------------:| :---------: |
| Fitbit Air | Location.Wrist|
| Garmin Fenix7 | Location.Wrist|
| Oura 4 | Location.Finger|

## Competency Question Name

**Competency Question:** "Which agents have no observations of a Sleep Measure?"

**Bridged Datasets:** Oura data, Google Fitbit, Amelia's data

**SPARQL Query:**

```sparql
PREFIX bio: <http://www.semanticweb.org/user/ontologies/2026/10/bio/>

SELECT ?agentID
WHERE {
  ?agent a bio:Actor ;
         bio:hasIdentifier/bio:identifierAsText ?agentID .
  FILTER NOT EXISTS {
    ?obs bio:hasFeatureOfInterest ?agent ;
         bio:observedProperty ?measure .
    ?measure a bio:SleepMeasure .
  }
}
ORDER BY ?agentID
```

**Results:**

| agentID   |
| :---------: |
| SUB101|
| SUB11 |
| SUB1910 |
| SUB4 |
| SUB400 |
| SUB500 |
| SUB693 |
| SUB700 |
| SUB890 |


## Competency Question Name

**Competency Question:** "What specific survey(s) did an agent answer?"

**Bridged Datasets:** Amelia's data

**SPARQL Query:**

```sparql
PREFIX bio: <http://www.semanticweb.org/user/ontologies/2026/10/bio/>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>

SELECT DISTINCT ?survey
WHERE {
  ?agent bio:hasIdentifier/bio:identifierAsText "SUB7"^^xsd:string .
  ?response a bio:Response ;
            bio:providedBy ?agent ;
            bio:answers ?item .
  ?survey bio:hasItem ?item .
}
ORDER BY ?survey
```

**Results:**
| survey              | 
| :------------------: | 
| Survey.FatigueRating         | 
| Survey.FlowScale | 
| Survey.NASA_TLX    |


## Competency Question Name

**Competency Question:** " What was the agent’s survey response?"

**Bridged Datasets:** Amelia's data

**SPARQL Query:**

```sparql
PREFIX bio:   <http://www.semanticweb.org/user/ontologies/2026/10/bio/>
PREFIX bio-r: <http://www.semanticweb.org/user/ontologies/2026/10/bio/resource#>
PREFIX xsd:   <http://www.w3.org/2001/XMLSchema#>

SELECT ?item ?value
WHERE {
  ?agent bio:hasIdentifier/bio:identifierAsText "SUB101"^^xsd:string .
  ?response a bio:Response ;
            bio:providedBy ?agent ;
            bio:answers ?item ;
            bio:hasResult/bio:hasQuantity/bio:hasQuantityValue/bio:hasNumericValue ?value .
  bio-r:Survey.FatigueRating bio:hasItem ?item .
}

```

**Results:**

| item | value              | 
| :------------:| :------------------: | 
| SurveyItem.fatigue | 3      | 
| SurveyItem.fatigue | 3 | 
| SurveyItem.fatigue | 3     |
| SurveyItem.fatigue | 3     |
| SurveyItem.fatigue | 3     |


## Competency Question Name

**Competency Question:** " What physiological measures were measured for an agent?"

**Bridged Datasets:** Amelia's data

**SPARQL Query:**

```sparql
PREFIX bio: <http://www.semanticweb.org/user/ontologies/2026/10/bio/>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>

SELECT DISTINCT ?measure
WHERE {
  ?agent bio:hasIdentifier/bio:identifierAsText "SUB101"^^xsd:string .
  ?obs bio:hasFeatureOfInterest ?agent ;
       bio:observedProperty ?measure .
  ?measure a bio:PhysiologicalMeasure .
}
ORDER BY ?measure
```

**Results:**

| measure              | 
| :------------------: | 
| HeartRate            | 
| HeartRateVariability | 
| RespiratoryRate      |
| SpO2                 |
| Stress               |


## Competency Question Name

**Competency Question:** " Which wearable(s) did the agents wear, and which model was each?"

**Bridged Datasets:** Oura data, Google Fitbit, Amelia's data, Stacie's data

**SPARQL Query:**

```sparql
PREFIX bio: <http://www.semanticweb.org/user/ontologies/2026/10/bio/>

SELECT ?agentID ?wearable ?model
WHERE {
  ?agent bio:hasIdentifier/bio:identifierAsText ?agentID ;
         bio:wears ?wearable .
  OPTIONAL { ?wearable bio:hasModel ?model }
}
ORDER BY ?agentID ?wearable

```

**Results:**

| agentID	| wearable |	model |
| :------------------: |  :------------------: |  :------------------: | 
| SUB101	| Wearable.SUB101_GarminWatch	| Garmin Fenix7 |
| SUB11	| Wearable.SUB11_GarminWatch |	Garmin Fenix7 |
| SUB1910 |	Wearable.SUB1910_GarminWatch |	Garmin Fenix7 |
| SUB4 |	Wearable.SUB4_Faros |	Faros 180 |
| SUB4	| Wearable.SUB4_GarminWatch |	Garmin Fenix7 |
| SUB400	|Wearable.SUB400_GarminWatch |	Garmin Fenix7 |
| SUB500 |	Wearable.SUB500_GarminWatch |	Garmin Fenix7 |
| SUB693 |	Wearable.SUB693_GarminWatch	Garmin | Fenix7 |
| SUB7 |	Wearable.SUB7_Fitbit |	FitbitAir |
| SUB7 |	Wearable.SUB7_GarminWatch	Garmin | Fenix7 |
| SUB7 |	Wearable.SUB7_OuraRing |	Oura 4 |
| SUB700 |	Wearable.SUB700_GarminWatch |	Garmin Fenix7 |
| SUB890 |	Wearable.SUB890_GarminWatch	Garmin | Fenix7 |

