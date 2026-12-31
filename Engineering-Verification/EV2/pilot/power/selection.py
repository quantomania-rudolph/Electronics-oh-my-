"""Curated, context-specific mappings of pinned upstream predicates.

Rule IDs are stable. Operand IDs refer to canonical concepts below; roles are
local to the declared subject, so a model must supply matching incident facts.
"""
EDG_FILES = {
    "ports": "edg/electronics_interfaces/VoltagePorts.py",
    "merge": "edg/circuits/PowerConditioning.py",
    "battery": "edg/abstract_parts/Battery.py",
    "fuse": "edg/abstract_parts/Fuse.py",
    "regulator": "edg/abstract_parts/VoltageRegulator.py",
}

# Local concept ID: (role, dimension/unit, rating kind, origin).
# Unspecified EDG timing is narrowed to one comparable steady-state/DC scenario.
CONCEPTS = {
    1: ("rail_forward_source_voltage", "V", "model_derived", "reviewed_derived"),
    2: ("rail_sink_operating_voltage_envelope", "V", "recommended", "reviewed_derived"),
    3: ("rail_forward_aggregate_load_current", "A", "model_derived", "reviewed_derived"),
    4: ("rail_forward_source_current_envelope", "A", "guaranteed", "source_fact"),
    5: ("rail_reverse_source_voltage", "V", "model_derived", "reviewed_derived"),
    6: ("rail_reverse_sink_voltage_envelope", "V", "recommended", "source_fact"),
    7: ("rail_reverse_sink_current_draw", "A", "model_derived", "reviewed_derived"),
    8: ("rail_reverse_source_current_envelope", "A", "guaranteed", "source_fact"),
    9: ("diode_path_voltage_ceiling_after_drop", "V", "model_derived", "reviewed_derived"),
    10: ("preferred_direct_path_voltage_floor", "V", "model_derived", "reviewed_derived"),
    11: ("priority_high_path_voltage_floor", "V", "model_derived", "reviewed_derived"),
    12: ("priority_low_path_voltage_ceiling", "V", "model_derived", "reviewed_derived"),
    13: ("battery_output_voltage", "V", "model_derived", "reviewed_derived"),
    14: ("battery_ground_adjusted_voltage_requirement", "V", "model_derived", "reviewed_derived"),
    15: ("battery_requested_discharge_current", "A", "model_derived", "reviewed_derived"),
    16: ("battery_discharge_current_envelope", "A", "guaranteed", "source_fact"),
    17: ("fuse_trip_current_rating", "A", "guaranteed", "source_fact"),
    18: ("fuse_trip_current_selection_window", "A", "model_derived", "reviewed_derived"),
    19: ("fuse_hold_current_rating", "A", "guaranteed", "source_fact"),
    20: ("fuse_hold_current_selection_window", "A", "model_derived", "reviewed_derived"),
    21: ("fuse_applied_open_circuit_voltage", "V", "model_derived", "reviewed_derived"),
    22: ("fuse_maximum_operating_voltage_envelope", "V", "absolute_maximum", "source_fact"),
    23: ("regulator_output_voltage", "V", "model_derived", "reviewed_derived"),
    24: ("regulator_requested_output_voltage_window", "V", "model_derived", "reviewed_derived"),
    25: ("component_dc_dissipated_power_magnitude", "W", "model_derived", "reviewed_derived"),
    26: ("component_dc_dissipation_rating_at_local_conditions", "W", "guaranteed", "source_fact"),
}

# Each key matches a selected require() in the pinned source. Enumerating every
# require() in these methods means missing or new selections fail closed.
METHODS = {
    "ports": ("VoltageLink", "contents"),
    "merge": None,  # The two selected methods are listed below.
    "battery": ("Battery", "__init__"),
    "fuse": ("Fuse", "contents"),
    "regulator": ("VoltageRegulator", "contents"),
}
MERGE_METHODS = (("SingleDiodePowerMerge", "__init__"), ("PriorityPowerOr", "contents"))

# Source class and original line -> (stable ID, concepts, title, qualification).
RULES = {
    ("VoltageLink", 66): (1, 1, 2, "Forward rail voltage fits the sink intersection",
                          "One declared source and all incident sinks share a reference. Use the reviewed intersection of every sink operating envelope."),
    ("VoltageLink", 69): (2, 3, 4, "Forward rail current fits the source envelope",
                          "Compare the sum across all simultaneous sink draws with the source envelope for the same thermal and operating conditions."),
    ("VoltageLink", 84): (3, 5, 6, "Backfeed voltage fits the upstream absorption envelope",
                          "A declared reverse source drives the upstream forward-source port in its absorbing role. Use that port's reverse voltage tolerance."),
    ("VoltageLink", 88): (4, 5, 2, "Backfeed voltage fits the downstream operating envelope",
                          "Backfeed energizes the same rail. Every incident sink operating limit must be used in the intersection, including the reverse-driving sink where modeled."),
    ("VoltageLink", 92): (5, 1, 6, "Forward rail voltage fits the upstream reverse-mode envelope",
                          "For the reverse-capable link, check its forward source voltage against the upstream port's reverse absorption window too."),
    ("VoltageLink", 99): (6, 7, 8, "Backfeed current draw fits the reverse source envelope",
                          "The original source now draws current. The sole declared reverse-driving sink supplies it. Do not substitute forward current or merge multiple source ratings."),
    ("SingleDiodePowerMerge", 32): (7, 9, 10, "Diode-side effective ceiling fits below direct-path floor",
                                    "Use upper diode-input voltage minus minimum qualified forward drop, compared with minimum direct-input voltage. Both sources and the source topology are declared."),
    ("PriorityPowerOr", 113): (8, 11, 12, "High-priority rail floor exceeds low-priority rail ceiling",
                                "The specific EDG diode-and-FET priority topology requires non-touching high and low input voltage envelopes. This check only proves their ordering."),
    ("Battery", 16): (9, 13, 14, "Battery output fits the requested ground-adjusted window",
                      "Compare the output with the design's requested battery window translated to the same ground reference. Use reviewed lineage for the ground adjustment."),
    ("Battery", 17): (10, 15, 16, "Battery discharge envelope contains the requested current",
                      "Use the selected pack's discharge envelope for the same state of charge and temperature. The requested discharge range has the role of demand."),
    ("Fuse", 51): (11, 17, 18, "Fuse trip rating fits the design selection window",
                   "Check the part's trip-current rating range against an independently specified selection window at matched conditions. Trip time and interrupt capacity are separate."),
    ("Fuse", 52): (12, 19, 20, "Fuse hold rating fits the design selection window",
                   "Check the part's guaranteed no-trip rating range against its selection window at matched temperature and duration. The trip rating may not fill this slot."),
    ("Fuse", 53): (13, 21, 22, "Fuse sees voltage within its operating rating",
                   "Use the protected circuit voltage the exact fuse can see after opening and the compatible DC rating. This check does not establish breaking capacity."),
    ("VoltageRegulator", 41): (14, 23, 24, "Regulator output fits its requested voltage window",
                               "Check the enclosure at the output for the same input, load and temperature scenario against the design's output requirement."),
}

DEFERRED = {
    ("VoltageLink", 75): "Reverse absorption capability is a port capability predicate; absence cannot be interpreted as rated support.",
    ("VoltageLink", 79): "Reverse source cardinality is a declared topology check; no exact numeric quantity can stand in for the incidence count.",
    ("Battery", 18): "Upper capacity endpoint alone cannot establish a minimum deliverable capacity for an uncertain battery. Discharge profile and cutoff are also required.",
}

FIT_DEFERRED = {
    "V/Vmax": "Upstream changes the stress key by class and collapses signed voltage to a magnitude. Rating role and polarity need qualified mappings.",
    "V/Vpmax": "Pulse rating has no verified duration or repetition matching in this row.",
    "I/Imax": "The current basis varies between operating point and transient RMS; the generic rating does not establish that basis.",
    "Vgs/Vgsmax": "Taking an absolute value is unsafe for asymmetric positive and negative gate limits; component semantics require separate review.",
    "Vcb/Vcbmax": "Device pin bias and voltage rating conditions are outside this adapter.",
    "Veb/Vebmax": "Device pin bias and voltage rating conditions are outside this adapter.",
}
