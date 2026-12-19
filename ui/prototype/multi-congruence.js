(function (root, factory) {
  const pairwise = root.MathCaseTwoCongruence || (typeof require === "function" ? require("./two-congruence.js") : null);
  const api = factory(pairwise);
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.MathCaseMultiCongruence = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (pairwise) {
  "use strict";

  if (!pairwise) throw new Error("The checked two-congruence certificate engine must load before the multi-congruence solver.");

  const CERTIFICATE_VERSION = "multi-congruence-certificate-v1";
  const CHECKER_VERSION = "prefix-composition-with-pairwise-exact-period-checks-v1";
  const MAX_CONGRUENCES = 8;
  const MAX_CONSTRAINT_DIGITS = 12;
  const MAX_INPUT_PERIOD_DIGITS = MAX_CONGRUENCES * MAX_CONSTRAINT_DIGITS;
  const MAX_PARAMETER_DIGITS = 100;

  function stableJson(value) {
    if (Array.isArray(value)) return "[" + value.map(stableJson).join(",") + "]";
    if (value && typeof value === "object") {
      return "{" + Object.keys(value).sort().map(key => JSON.stringify(key) + ":" + stableJson(value[key])).join(",") + "}";
    }
    return JSON.stringify(value);
  }

  function exactKeys(value, keys) {
    return !!value && typeof value === "object" && !Array.isArray(value)
      && stableJson(Object.keys(value).sort()) === stableJson([...keys].sort());
  }

  function parseSigned(text, label, maxDigits = MAX_CONSTRAINT_DIGITS) {
    const value = String(text ?? "");
    if (!new RegExp("^-?[0-9]{1," + maxDigits + "}$").test(value)) {
      throw new Error(label + " must be a signed whole integer with at most " + maxDigits + " digits.");
    }
    return BigInt(value);
  }

  function parseModulus(text, label) {
    const value = String(text ?? "");
    if (!new RegExp("^[0-9]{1," + MAX_CONSTRAINT_DIGITS + "}$").test(value)) {
      throw new Error(label + " must be a positive whole number with at most " + MAX_CONSTRAINT_DIGITS + " digits.");
    }
    const modulus = BigInt(value);
    if (modulus <= 0n) throw new Error(label + " must be greater than zero.");
    return modulus;
  }

  function positiveRemainder(value, modulus) {
    const remainder = value % modulus;
    return remainder < 0n ? remainder + modulus : remainder;
  }

  function normalizeInputs(values) {
    if (!Array.isArray(values) || values.length < 2 || values.length > MAX_CONGRUENCES) {
      throw new Error("Enter between 2 and " + MAX_CONGRUENCES + " congruences.");
    }
    return values.map((item, index) => {
      if (!exactKeys(item, ["residue", "modulus"])) throw new Error("Congruence " + (index + 1) + " must contain one residue and one modulus.");
      return {
        residue: parseSigned(item.residue, "remainder " + (index + 1)).toString(),
        modulus: parseModulus(item.modulus, "modulus " + (index + 1)).toString()
      };
    });
  }

  function gcd(a, b) {
    let left = a < 0n ? -a : a;
    let right = b < 0n ? -b : b;
    while (right !== 0n) [left, right] = [right, left % right];
    return left;
  }

  function exactPeriod(inputs) {
    return inputs.reduce((period, item) => {
      const modulus = BigInt(item.modulus);
      return (period / gcd(period, modulus)) * modulus;
    }, 1n);
  }

  function computeCertificate(values) {
    const inputs = normalizeInputs(values);
    const first = inputs[0];
    let family = {
      least_nonnegative: positiveRemainder(BigInt(first.residue), BigInt(first.modulus)).toString(),
      exact_period: first.modulus
    };
    const steps = [];

    for (let index = 1; index < inputs.length; index++) {
      const next = inputs[index];
      const pairCertificate = pairwise.computeCertificate({
        residue1: family.least_nonnegative,
        modulus1: family.exact_period,
        residue2: next.residue,
        modulus2: next.modulus
      });
      const pairCheck = pairwise.verifyCertificate(pairCertificate);
      if (!pairCheck.valid) throw new Error("The checked merge at congruence " + (index + 1) + " failed verification.");
      steps.push({ constraint_index: index, pair_certificate: pairCertificate });
      if (pairCertificate.outcome === "NO_COMMON_SOLUTION") {
        return {
          certificate_version: CERTIFICATE_VERSION,
          inputs,
          initial_family: {
            least_nonnegative: positiveRemainder(BigInt(first.residue), BigInt(first.modulus)).toString(),
            exact_period: first.modulus
          },
          steps,
          outcome: "NO_COMMON_SOLUTION",
          solution_family: null,
          failure_index: index
        };
      }
      family = pairCertificate.solution_family;
    }

    return {
      certificate_version: CERTIFICATE_VERSION,
      inputs,
      initial_family: {
        least_nonnegative: positiveRemainder(BigInt(first.residue), BigInt(first.modulus)).toString(),
        exact_period: first.modulus
      },
      steps,
      outcome: "ALL_INTEGER_SOLUTIONS",
      solution_family: family,
      failure_index: null
    };
  }

  function verifyCertificate(value) {
    const fail = reason => ({
      valid: false,
      schema_valid: false,
      outcome: value && value.outcome,
      checks: {},
      reason
    });
    try {
      if (!exactKeys(value, ["certificate_version", "inputs", "initial_family", "steps", "outcome", "solution_family", "failure_index"])
        || value.certificate_version !== CERTIFICATE_VERSION) return fail("The multi-congruence certificate has an unsupported shape or version.");
      const inputs = normalizeInputs(value.inputs);
      if (stableJson(inputs) !== stableJson(value.inputs)) return fail("Congruence inputs must use canonical decimal strings.");
      if (!exactKeys(value.initial_family, ["least_nonnegative", "exact_period"])) return fail("The first solution family has an unsupported shape.");
      const first = inputs[0];
      const initial = value.initial_family;
      const initialValue = BigInt(initial.least_nonnegative);
      const initialPeriod = BigInt(initial.exact_period);
      const expectedInitial = positiveRemainder(BigInt(first.residue), BigInt(first.modulus));
      const initialValid = initial.least_nonnegative === expectedInitial.toString()
        && initial.exact_period === first.modulus
        && initialValue >= 0n && initialValue < initialPeriod;
      if (!initialValid) return {
        valid: false, schema_valid: true, outcome: value.outcome,
        checks: { normalized_inputs_valid: true, initial_family_valid: false },
        reason: "The initial family does not match the first normalized congruence."
      };
      if (!Array.isArray(value.steps) || value.steps.length < 1 || value.steps.length > inputs.length - 1) {
        return { valid: false, schema_valid: true, outcome: value.outcome, checks: { normalized_inputs_valid: true, initial_family_valid: true }, reason: "The certificate has an invalid number of merge steps." };
      }

      let family = { least_nonnegative: initial.least_nonnegative, exact_period: initial.exact_period };
      const checks = {
        normalized_inputs_valid: true,
        initial_family_valid: true,
        merge_certificates_valid: false,
        all_inputs_bound: false,
        final_membership_valid: false,
        least_nonnegative_valid: false,
        exact_period_valid: false,
        all_solutions_covered: false,
        incompatibility_witness_valid: true
      };
      let sawFailure = false;
      for (let stepIndex = 0; stepIndex < value.steps.length; stepIndex++) {
        const step = value.steps[stepIndex];
        const constraintIndex = stepIndex + 1;
        if (!exactKeys(step, ["constraint_index", "pair_certificate"]) || step.constraint_index !== constraintIndex) {
          return { valid: false, schema_valid: true, outcome: value.outcome, checks, reason: "A merge step is missing, reordered, or bound to the wrong constraint." };
        }
        const pair = step.pair_certificate;
        const pairResult = pairwise.verifyCertificate(pair);
        const next = inputs[constraintIndex];
        const expectedInputs = {
          residue1: family.least_nonnegative,
          modulus1: family.exact_period,
          residue2: next.residue,
          modulus2: next.modulus
        };
        if (!pairResult.valid || stableJson(pair.inputs) !== stableJson(expectedInputs)) {
          return { valid: false, schema_valid: true, outcome: value.outcome, checks, reason: "A pairwise merge failed or is not bound to the previous family and next input." };
        }
        if (pair.outcome === "NO_COMMON_SOLUTION") {
          sawFailure = true;
          if (stepIndex !== value.steps.length - 1 || value.steps.length !== constraintIndex
            || value.outcome !== "NO_COMMON_SOLUTION" || value.solution_family !== null || value.failure_index !== constraintIndex) {
            return { valid: false, schema_valid: true, outcome: value.outcome, checks, reason: "An incompatible prefix must be the final recorded step and preserve its failure index." };
          }
          checks.merge_certificates_valid = true;
          checks.all_inputs_bound = true;
          checks.incompatibility_witness_valid = pairResult.checks.incompatibility_witness_valid === true;
          const valid = checks.normalized_inputs_valid && checks.initial_family_valid
            && checks.merge_certificates_valid && checks.all_inputs_bound && checks.incompatibility_witness_valid;
          return {
            valid, schema_valid: true, outcome: value.outcome, inputs, checks,
            reason: valid
              ? "The checked merge at congruence " + (constraintIndex + 1) + " has no solution, so the full system has no solution."
              : "The incompatibility witness for the first impossible merge failed."
          };
        }
        family = pair.solution_family;
      }

      if (sawFailure || value.steps.length !== inputs.length - 1 || value.outcome !== "ALL_INTEGER_SOLUTIONS"
        || value.failure_index !== null || !exactKeys(value.solution_family, ["least_nonnegative", "exact_period"])
        || stableJson(value.solution_family) !== stableJson(family)) {
        return { valid: false, schema_valid: true, outcome: value.outcome, checks, reason: "A compatible certificate must merge every input and expose the final checked family." };
      }
      const representative = BigInt(family.least_nonnegative);
      const period = BigInt(family.exact_period);
      const expectedPeriod = exactPeriod(inputs);
      checks.merge_certificates_valid = true;
      checks.all_inputs_bound = true;
      checks.final_membership_valid = inputs.every(item => positiveRemainder(representative - BigInt(item.residue), BigInt(item.modulus)) === 0n);
      checks.least_nonnegative_valid = representative >= 0n && representative < period;
      checks.exact_period_valid = period === expectedPeriod && period > 0n && period.toString().length <= MAX_INPUT_PERIOD_DIGITS;
      checks.all_solutions_covered = checks.exact_period_valid
        && inputs.every(item => period % BigInt(item.modulus) === 0n);
      const valid = Object.values(checks).every(Boolean);
      return {
        valid, schema_valid: true, outcome: value.outcome, inputs, checks,
        reason: valid
          ? "Every input is bound to a checked pairwise merge; the representative satisfies every congruence and the exact lcm period covers every solution."
          : "A final membership, least-representative, or exact-period check failed."
      };
    } catch (error) {
      return fail(String(error && error.message || error));
    }
  }

  function checkFamilyMember(certificate, parameter) {
    const verified = verifyCertificate(certificate);
    if (!verified.valid) throw new Error("Cannot check a family member from an invalid multi-congruence certificate.");
    if (certificate.outcome !== "ALL_INTEGER_SOLUTIONS" || !certificate.solution_family) {
      throw new Error("A solution-family member exists only when the full congruence system is compatible.");
    }
    const k = parseSigned(parameter, "family parameter", MAX_PARAMETER_DIGITS);
    const family = certificate.solution_family;
    const representative = BigInt(family.least_nonnegative);
    const period = BigInt(family.exact_period);
    const result = representative + period * k;
    const checks = certificate.inputs.map(item => {
      const modulus = BigInt(item.modulus);
      const expected = positiveRemainder(BigInt(item.residue), modulus);
      const remainder = positiveRemainder(result, modulus);
      const quotient = (result - remainder) / modulus;
      return {
        modulus: modulus.toString(),
        quotient: quotient.toString(),
        remainder: remainder.toString(),
        expected_remainder: expected.toString(),
        matches: remainder === expected
      };
    });
    return {
      valid: checks.every(item => item.matches),
      parameter: k.toString(),
      value: result.toString(),
      checks,
      boundary: { result_class: "LOCAL_MULTI_CONGRUENCE_FAMILY_MEMBER_CHECK", proof_execution: "NOT_RUN", gate_effect: "NONE" }
    };
  }

  return {
    CERTIFICATE_VERSION,
    CHECKER_VERSION,
    MAX_CONGRUENCES,
    MAX_CONSTRAINT_DIGITS,
    MAX_INPUT_PERIOD_DIGITS,
    normalizeInputs,
    computeCertificate,
    verifyCertificate,
    checkFamilyMember
  };
});
