"""Synthetic data set: fictional "Demo Heat Sealer HS-DEMO".

The data is fixed text, so the output is the same on every run (no randomness).
Planted defects, one each: VK001 REQ-009, VK002 TC-011, VK003 TC-004, VK004 TC-012,
VK005 REQ-002, VK007 TC-003, VK008 TC-010, VK011 TC-006.
"""
import os

FILES = {
    "requirements.csv": """\
req_id,text,risk,stage,source
REQ-001,Seal temperature holds within limits,high,OQ,URS-DEMO-1 s3.2
REQ-002,Operator display shows alarm text for a seal fault,high,OQ,URS-DEMO-1 s4.1
REQ-003,Seal pressure holds within limits,medium,OQ,URS-DEMO-1 s3.3
REQ-004,Dwell time holds within limits,medium,OQ,URS-DEMO-1 s3.4
REQ-005,HS-DEMO sealer is installed as shown on the layout drawing,low,IQ,URS-DEMO-1 s2.1
REQ-006,Supply voltage is within the nameplate range,low,IQ,URS-DEMO-1 s2.2
REQ-007,Production seals meet the peel strength limit,high,PQ,URS-DEMO-1 s5.1
REQ-008,Production seals meet the visual defect limit,medium,PQ,URS-DEMO-1 s5.2
REQ-009,Audit log records each parameter change,medium,OQ,URS-DEMO-1 s6.1
REQ-010,Temperature sensor calibration is current,low,IQ,URS-DEMO-1 s2.3
""",
    "limits.csv": """\
param_id,req_id,name,unit,lower,upper,nominal
P-01,REQ-001,Seal temperature,degC,148.0,152.0,150.0
P-02,REQ-003,Seal pressure,bar,2.0,3.0,2.5
P-03,REQ-004,Dwell time,s,1.0,2.0,1.5
P-04,REQ-006,Supply voltage,V,207,253,230
P-05,REQ-007,Seal peel strength,N/15mm,12.0,,
P-06,REQ-008,Visual defect rate,%,,0.5,
P-07,REQ-010,Calibration age,days,,365,
P-08,REQ-005,Layout match,,,,
""",
    "tests.csv": """\
test_id,req_ids,stage,method,param_id,samples_planned,steps
TC-001,REQ-001,OQ,scripted,P-01,3,Set 150 degC|Hold 10 min|Record peak temperature
TC-002,REQ-002,OQ,unscripted,,1,Force a seal fault|Read the display
TC-003,REQ-001,OQ,scripted,P-01,3,Set 152 degC|Hold 10 min|Record peak temperature
TC-004,REQ-003,OQ,scripted,P-02,3,Set 2.5 bar|Run 20 cycles|Record peak pressure
TC-005,REQ-004,OQ,scripted,P-03,3,Set 1.5 s|Run 20 cycles|Record dwell time
TC-006,REQ-005,OQ,scripted,P-08,1,Compare the installation to drawing DWG-DEMO-01|Record differences
TC-007,REQ-006;REQ-010,IQ,scripted,P-04,1,Measure supply voltage|Check calibration label date
TC-008,REQ-007,PQ,scripted,P-05,299,Run production lot|Peel test each sample|Record minimum strength
TC-009,REQ-008,PQ,scripted,P-06,59,Run production lot|Inspect each seal|Record defect rate
TC-010,REQ-007,PQ,scripted,P-05,30,Run short lot|Peel test each sample|Record minimum strength
TC-011,REQ-099,OQ,scripted,,1,Start the sealer|Record the start-up screen
TC-012,REQ-010,IQ,scripted,P-07,1,Read calibration certificate|Record calibration age
""",
    "results.csv": """\
test_id,run_id,measured,samples_tested,failures,outcome,executed_by,executed_on
TC-001,R1,151.2,3,0,pass,Tester A,2026-01-15
TC-001,R2,150.8,3,0,pass,Tester A,2026-01-15
TC-002,R1,,1,0,pass,Tester B,2026-01-15
TC-003,R1,153.1,3,0,pass,Tester A,2026-01-16
TC-004,R1,2.6,3,0,pass,Tester B,2026-01-16
TC-004,R2,3.2,3,1,fail,Tester B,2026-01-20
TC-005,R1,1.4,3,0,pass,Tester A,2026-01-16
TC-005,R2,1.6,3,0,pass,Tester A,2026-01-17
TC-006,R1,,1,0,pass,Tester C,2026-01-12
TC-007,R1,231.0,1,0,pass,Tester C,2026-01-12
TC-008,R1,14.2,150,0,pass,Tester A,2026-02-02
TC-008,R2,13.8,150,0,pass,Tester A,2026-02-03
TC-009,R1,0.0,30,0,pass,Tester B,2026-02-02
TC-009,R2,0.0,29,0,pass,Tester B,2026-02-03
TC-010,R1,13.5,30,0,pass,Tester A,2026-02-04
TC-011,R1,,1,0,pass,Tester C,2026-01-15
""",
}

# Extra files for the CSA planner and the capability import. Written to new names only.
EXTRA_FILES = {
    "requirements_csa.csv": """req_id,text,risk,stage,source,csa_impact,vendor_evidence
REQ-001,Seal temperature holds within limits,high,OQ,URS-DEMO-1 s3.2,,
REQ-002,Operator display shows alarm text for a seal fault,high,OQ,URS-DEMO-1 s4.1,not-high,
REQ-003,Seal pressure holds within limits,medium,OQ,URS-DEMO-1 s3.3,,
REQ-004,Dwell time holds within limits,medium,OQ,URS-DEMO-1 s3.4,,
REQ-005,HS-DEMO sealer is installed as shown on the layout drawing,low,IQ,URS-DEMO-1 s2.1,,yes
REQ-006,Supply voltage is within the nameplate range,low,IQ,URS-DEMO-1 s2.2,,
REQ-007,Production seals meet the peel strength limit,high,PQ,URS-DEMO-1 s5.1,,
REQ-008,Production seals meet the visual defect limit,medium,PQ,URS-DEMO-1 s5.2,high,
REQ-009,Audit log records each parameter change,medium,OQ,URS-DEMO-1 s6.1,,
REQ-010,Temperature sensor calibration is current,low,IQ,URS-DEMO-1 s2.3,,
""",
    "capability.json": """{
  "characteristics": [
    {
      "control_limits": {"center": 150.1, "chart": "imr", "lcl": 148.9, "ucl": 151.3},
      "cp": 1.667, "cpk": 1.583, "lsl": 148.0, "mean": 150.1, "n": 60, "param_id": "P-01",
      "pp": 1.6, "ppk": 1.5, "rules_fired": [], "sigma_within": 0.4, "usl": 152.0
    },
    {
      "control_limits": {"center": 2.7, "chart": "imr", "lcl": 2.34, "ucl": 3.06},
      "cpk": 0.833, "lsl": 2.0, "mean": 2.7, "n": 25, "param_id": "P-02",
      "rules_fired": ["rule 1"], "sigma_within": 0.12, "usl": 3.0
    },
    {
      "control_limits": {"center": 1.5, "chart": "imr", "lcl": 1.2, "ucl": 1.8},
      "cpk": 1.667, "lsl": 1.0, "mean": 1.5, "n": 45, "param_id": "P-03",
      "rules_fired": [], "sigma_within": 0.1, "usl": 2.0
    }
  ],
  "generated_on": "2026-11-10",
  "schema": "vkit-capability/1",
  "source": "synthetic"
}
""",
}


def write_extra_sample_data(out_dir):
    """Write requirements_csa.csv and capability.json. Return their paths in a dict name -> path."""
    os.makedirs(out_dir, exist_ok=True)
    paths = {}
    for name, text in EXTRA_FILES.items():
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        paths[name] = path
    return paths


def write_sample_data(out_dir):
    """Write the four sample CSV files. Return their paths in a dict kind -> path."""
    os.makedirs(out_dir, exist_ok=True)
    paths = {}
    for name, text in FILES.items():
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        paths[name[:-4]] = path
    return paths
