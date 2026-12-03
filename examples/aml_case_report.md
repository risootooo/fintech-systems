# AML Case Report

Generated 2026-12-03T11:17:12.596760+00:00 · 8 case(s) · all underlying data is synthetic.

## AML-001 -- circular_flow

- **Accounts:** person-01, person-47, person-45
- **Amount:** 619.50
- **Summary:** Circular flow person-01 -> person-47 -> person-45 -> person-01: 2,281.71 moved around the loop; up to 619.50 (the smallest leg) could have returned to its origin.
- **Evidence:**
  - `{"from": "person-01", "to": "person-47", "total_amount": 619.5, "transfers": 1}`
  - `{"from": "person-47", "to": "person-45", "total_amount": 812.79, "transfers": 1}`
  - `{"from": "person-45", "to": "person-01", "total_amount": 849.42, "transfers": 1}`

## AML-002 -- circular_flow

- **Accounts:** person-03, person-47, person-51, person-56
- **Amount:** 537.76
- **Summary:** Circular flow person-03 -> person-47 -> person-51 -> person-56 -> person-03: 2,657.39 moved around the loop; up to 537.76 (the smallest leg) could have returned to its origin.
- **Evidence:**
  - `{"from": "person-03", "to": "person-47", "total_amount": 930.04, "transfers": 1}`
  - `{"from": "person-47", "to": "person-51", "total_amount": 537.76, "transfers": 1}`
  - `{"from": "person-51", "to": "person-56", "total_amount": 644.37, "transfers": 1}`
  - `{"from": "person-56", "to": "person-03", "total_amount": 545.22, "transfers": 1}`

## AML-003 -- circular_flow

- **Accounts:** person-05, person-50, person-60, person-41, person-08
- **Amount:** 386.40
- **Summary:** Circular flow person-05 -> person-50 -> person-60 -> person-41 -> person-08 -> person-05: 2,268.46 moved around the loop; up to 386.40 (the smallest leg) could have returned to its origin.
- **Evidence:**
  - `{"from": "person-05", "to": "person-50", "total_amount": 386.4, "transfers": 1}`
  - `{"from": "person-50", "to": "person-60", "total_amount": 576.78, "transfers": 1}`
  - `{"from": "person-60", "to": "person-41", "total_amount": 500.4, "transfers": 1}`
  - `{"from": "person-41", "to": "person-08", "total_amount": 416.61, "transfers": 1}`
  - `{"from": "person-08", "to": "person-05", "total_amount": 388.27, "transfers": 1}`

## AML-004 -- circular_flow

- **Accounts:** person-36, person-56, person-39, person-48
- **Amount:** 387.23
- **Summary:** Circular flow person-36 -> person-56 -> person-39 -> person-48 -> person-36: 1,851.24 moved around the loop; up to 387.23 (the smallest leg) could have returned to its origin.
- **Evidence:**
  - `{"from": "person-36", "to": "person-56", "total_amount": 387.23, "transfers": 1}`
  - `{"from": "person-56", "to": "person-39", "total_amount": 538.79, "transfers": 1}`
  - `{"from": "person-39", "to": "person-48", "total_amount": 481.17, "transfers": 1}`
  - `{"from": "person-48", "to": "person-36", "total_amount": 444.05, "transfers": 1}`

## AML-005 -- circular_flow

- **Accounts:** person-45, person-60, person-52
- **Amount:** 433.13
- **Summary:** Circular flow person-45 -> person-60 -> person-52 -> person-45: 1,901.65 moved around the loop; up to 433.13 (the smallest leg) could have returned to its origin.
- **Evidence:**
  - `{"from": "person-45", "to": "person-60", "total_amount": 802.6, "transfers": 1}`
  - `{"from": "person-60", "to": "person-52", "total_amount": 433.13, "transfers": 1}`
  - `{"from": "person-52", "to": "person-45", "total_amount": 665.92, "transfers": 1}`

## AML-006 -- circular_flow

- **Accounts:** ring-a, ring-b, ring-c
- **Amount:** 46,600.00
- **Summary:** Circular flow ring-a -> ring-b -> ring-c -> ring-a: 141,900.00 moved around the loop; up to 46,600.00 (the smallest leg) could have returned to its origin.
- **Evidence:**
  - `{"from": "ring-a", "to": "ring-b", "total_amount": 48000.0, "transfers": 1}`
  - `{"from": "ring-b", "to": "ring-c", "total_amount": 47300.0, "transfers": 1}`
  - `{"from": "ring-c", "to": "ring-a", "total_amount": 46600.0, "transfers": 1}`

## AML-007 -- fan_in

- **Accounts:** collector-1, mule-01, mule-02, mule-03, mule-04, mule-05, mule-06, mule-07, mule-08, mule-09, mule-10
- **Amount:** 33,881.98
- **Summary:** Fan-in: collector-1 received 33,881.98 from 10 distinct senders (threshold 8) -- collector pattern consistent with a mule account.
- **Evidence:**
  - `{"from": "mule-01", "to": "collector-1", "total_amount": 2302.64, "transfers": 1}`
  - `{"from": "mule-02", "to": "collector-1", "total_amount": 4459.61, "transfers": 1}`
  - `{"from": "mule-03", "to": "collector-1", "total_amount": 3956.59, "transfers": 1}`
  - `{"from": "mule-04", "to": "collector-1", "total_amount": 2868.01, "transfers": 1}`
  - `{"from": "mule-05", "to": "collector-1", "total_amount": 3070.95, "transfers": 1}`
  - `{"from": "mule-06", "to": "collector-1", "total_amount": 2926.43, "transfers": 1}`
  - `{"from": "mule-07", "to": "collector-1", "total_amount": 3264.9, "transfers": 1}`
  - `{"from": "mule-08", "to": "collector-1", "total_amount": 2853.08, "transfers": 1}`
  - `{"from": "mule-09", "to": "collector-1", "total_amount": 4123.94, "transfers": 1}`
  - `{"from": "mule-10", "to": "collector-1", "total_amount": 4055.83, "transfers": 1}`

## AML-008 -- structuring

- **Accounts:** smurf-1
- **Amount:** 57,404.04
- **Summary:** Structuring: smurf-1 made 6 transfers of 9,000-10,000 (just below the 10,000 reporting threshold) within 24h, totalling 57,404.04.
- **Evidence:**
  - `{"transfer_id": 194, "sender": "smurf-1", "receiver": "vendor-9", "amount": 9263.32, "timestamp": "2026-01-09T10:00:00+00:00", "synthetic": true}`
  - `{"transfer_id": 195, "sender": "smurf-1", "receiver": "vendor-9", "amount": 9776.47, "timestamp": "2026-01-09T10:35:00+00:00", "synthetic": true}`
  - `{"transfer_id": 196, "sender": "smurf-1", "receiver": "vendor-9", "amount": 9581.35, "timestamp": "2026-01-09T11:10:00+00:00", "synthetic": true}`
  - `{"transfer_id": 197, "sender": "smurf-1", "receiver": "vendor-9", "amount": 9697.22, "timestamp": "2026-01-09T11:45:00+00:00", "synthetic": true}`
  - `{"transfer_id": 198, "sender": "smurf-1", "receiver": "vendor-9", "amount": 9624.39, "timestamp": "2026-01-09T12:20:00+00:00", "synthetic": true}`
  - `{"transfer_id": 199, "sender": "smurf-1", "receiver": "vendor-9", "amount": 9461.29, "timestamp": "2026-01-09T12:55:00+00:00", "synthetic": true}`
