"""Local trusted fixture adapters for explicitly idealized relationships."""


def shunt_drop(inputs):
    """Differential voltage across the declared positive ideal shunt."""
    return {"volts": inputs["amps"] * inputs["ohms"]}


def input_current(inputs):
    """Ideal steady input demand with explicit nonzero voltage and efficiency."""
    if inputs["eta"].lo <= 0 or inputs["eta"].hi > 1:
        raise ValueError("efficiency must be in (0, 1]")
    return {"amps": inputs["watts"] / (inputs["vin"] * inputs["eta"])}
