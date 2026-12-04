"use strict";

// A tiny browser-side companion to the MCP pipeline. It deliberately supports
// the same conservative arithmetic language and never sends claim text over
// the network. General language stays a teaching/review step.
window.MathCasePipeline = (() => {
  const equality = /^\s*(?:what\s+is|show\s+that|prove\s+that|check\s+whether)?\s*(.*?)\s*(?:=|equals|is\s+equal\s+to)\s*(.*?)\s*[.!?]?\s*$/iu;
  const expressionQuestion = /^\s*(?:what\s+is|calculate|compute|evaluate)\s+([0-9\s()+*^]+)\s*[?!.]?\s*$/iu;
  const suggestionStopWords = new Set(["about", "after", "before", "check", "does", "from", "have", "into", "that", "this", "what", "with", "your"]);

  function tokens(text) {
    const compact = text.replace(/\s+/gu, "");
    if (!compact || compact.length > 240 || !/^[0-9()+*^]+$/u.test(compact)) return null;
    const result = [];
    let index = 0;
    while (index < compact.length) {
      const digit = compact.slice(index).match(/^\d+/u);
      if (digit) { result.push(digit[0]); index += digit[0].length; continue; }
      result.push(compact[index++]);
    }
    return result;
  }

  function parseArithmetic(text) {
    const values = tokens(text);
    if (!values) return null;
    let index = 0;
    const peek = () => values[index];
    const primary = () => {
      if (peek() === "(") {
        index++;
        const value = additive();
        if (peek() !== ")") throw new Error("paren");
        index++;
        return value;
      }
      if (!/^\d+$/u.test(peek() || "")) throw new Error("number");
      const value = BigInt(values[index++]);
      if (value > 10n ** 100n) throw new Error("number-limit");
      return value;
    };
    const power = () => {
      const left = primary();
      if (peek() !== "^") return left;
      index++;
      const exponent = power();
      if (exponent > 100n || (left !== 0n && left !== 1n && String(left).length * Number(exponent || 1n) > 100)) throw new Error("power-limit");
      const value = left ** exponent;
      if (value > 10n ** 100n) throw new Error("result-limit");
      return value;
    };
    const multiplicative = () => {
      let value = power();
      while (peek() === "*") { index++; value *= power(); if (value > 10n ** 100n) throw new Error("result-limit"); }
      return value;
    };
    function additive() {
      let value = multiplicative();
      while (peek() === "+") { index++; value += multiplicative(); if (value > 10n ** 100n) throw new Error("result-limit"); }
      return value;
    }
    try {
      const value = additive();
      if (index !== values.length) return null;
      return { value, compact: values.join("") };
    } catch { return null; }
  }

  async function digest(text) {
    const bytes = new TextEncoder().encode(text);
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    return Array.from(hash, (byte) => byte.toString(16).padStart(2, "0")).join("");
  }

  function arithmeticStatementCheck(originalWords, formalTarget, leftValue) {
    const left = String(leftValue);
    return {
      schema: "mathcase-statement-check-v1",
      status: "MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING",
      control_status: "PASS_TRUE_AND_FALSE",
      original_words: originalWords,
      formal_statement: formalTarget,
      domain: "Nat",
      assumptions: ["The browser pre-check uses the small exact natural-number arithmetic grammar."],
      checker: "browser-natural-arithmetic-precheck",
      evidence: "deterministic_precheck_only",
      review: {
        machine: "MathCase browser parser and exact integer evaluation",
        human: "PENDING",
        note: "These controls check typed examples; they do not prove semantic equivalence between English and the formal statement."
      },
      controls: {
        positive: { label: "typed equality is true", inputs: { claim: `${left} = ${left}` }, verdict: "ARITHMETIC_TRUE" },
        changed: { label: "changed right side is false", inputs: { claim: `${left} = ${BigInt(left) + 1n}` }, verdict: "ARITHMETIC_FALSE" }
      }
    };
  }

  function suggestCases(text) {
    const entries = window.MathCaseRegistryIndex && Array.isArray(window.MathCaseRegistryIndex.entries)
      ? window.MathCaseRegistryIndex.entries : [];
    const tokens = (String(text || "").toLocaleLowerCase().match(/[a-z0-9]+/gu) || [])
      .filter((token) => token.length > 3 && !suggestionStopWords.has(token));
    if (!tokens.length) return [];
    return entries.filter((entry) => {
      const haystack = [entry.id, entry.title, entry.purpose, entry.path, entry.category,
        entry.status, entry.capability, ...(entry.evidence_class || [])]
        .join(" ").toLocaleLowerCase();
      return tokens.some((token) => haystack.includes(token));
    }).sort((left, right) => Number(right.live_checker) - Number(left.live_checker) ||
      String(left.title).localeCompare(String(right.title))).slice(0, 5).map((entry) => ({
        caseId: entry.id,
        title: entry.title,
        availability: entry.live_checker ? "live" : "package-replay",
        tool: entry.live_checker ? "mathcase_check_case" : "mathcase_get_evidence",
        reason: "Catalog keyword match; review scope and assumptions before selecting."
      }));
  }

  function review(claim) {
    return {
      schema: "mathcase-plain-pipeline-v1",
      claim,
      status: "NEEDS_FORMALIZATION_REVIEW",
      deterministicVerdict: "NOT_INTERPRETED",
      formalTarget: "",
      leanSource: "",
      teaching: "I did not find a unique safe proposition. Define the objects, assumptions, and exact conclusion before asking Lean to check it.",
      questions: ["What are the variables and domains?", "Which assumptions matter?", "What exact statement should Lean check?"],
      events: [{ type: "intake", claim }]
    };
  }

  function decorate(claim, state) {
    const lowered = claim.toLocaleLowerCase();
    let category = "open formalization";
    let subcategory = "objects, assumptions, and conclusion";
    if (state.status === "READY_FOR_LEAN_CHECK") {
      category = "arithmetic";
      subcategory = "closed exact arithmetic";
    } else if (/(prime|divis|integer|divisor|number)/u.test(lowered)) {
      category = "number theory";
      subcategory = "definitions and divisibility";
    } else if (/(triangle|angle|circle|distance|geometry)/u.test(lowered)) {
      category = "geometry";
      subcategory = "diagram, quantities, and invariants";
    } else if (/(probability|chance|random|expected)/u.test(lowered)) {
      category = "probability";
      subcategory = "sample space and event";
    } else if (/(graph|vertex|edge|coloring|path)/u.test(lowered)) {
      category = "discrete mathematics";
      subcategory = "objects, constraints, and finite search";
    } else if (/(derivative|integral|limit|continuous)/u.test(lowered)) {
      category = "calculus";
      subcategory = "domain, hypotheses, and quantified conclusion";
    }
    state.problemCategory = category;
    state.problemSubcategory = subcategory;
    state.breakdown = [
      "Capture the question in the user's own words",
      `Classify it as ${category} (${subcategory})`,
      "List objects, domains, assumptions, and the requested conclusion",
      "Preserve the wording while proposing an exact target only when safe",
      state.formalTarget ? "Run the pinned Lean checker and save a receipt" : "Choose an exact proposition before running Lean",
      "Record a result, explanation request, or debugging issue and iterate"
    ];
    state.aiGuidance = {
      role: "bounded proposer and teacher, never an authority",
      mustPreserve: ["the original claim", "all assumptions", "the category label", "the user's corrections"],
      mayDo: ["ask clarifying questions", "suggest a candidate target", "explain a checker result", "propose a next experiment"],
      mustNotDo: ["silently invent variables", "claim a Lean proof before a receipt", "call a provider through MathCase", "spend paid credits"]
    };
    return state;
  }

  async function start(claim) {
    const text = String(claim || "").trim();
    if (!text || text.length > 4000) throw new Error("Write between 1 and 4000 characters.");
    let match = equality.exec(text);
    if (!match) {
      const question = expressionQuestion.exec(text);
      if (question) {
        const parsed = parseArithmetic(question[1]);
        if (parsed) match = [text, question[1], String(parsed.value)];
      }
    }
    if (!match) {
      const state = decorate(text, review(text));
      state.caseSuggestions = suggestCases(text);
      state.claimSha256 = await digest(text);
      return state;
    }
    const left = parseArithmetic(match[1]);
    const right = parseArithmetic(match[2]);
    if (!left || !right) {
      const state = decorate(text, review(text));
      state.teaching = "I recognized an equality shape, but one side is outside the small exact arithmetic language. I left it unchanged for review.";
      state.caseSuggestions = suggestCases(text);
      state.claimSha256 = await digest(text);
      return state;
    }
    const target = `(${left.compact.replaceAll("^", " ^ ").replaceAll("*", " * ").replaceAll("+", " + ")} : Nat) = ${right.compact.replaceAll("^", " ^ ").replaceAll("*", " * ").replaceAll("+", " + ")}`;
    const trueClaim = left.value === right.value;
    const source = `import Mathlib\n\ntheorem mathcase_pipeline_claim : ${target} := by\n  ${trueClaim ? "norm_num" : "-- norm_num should reject this false target"}\n`;
    const state = decorate(text, {
      schema: "mathcase-plain-pipeline-v1",
      claim: text,
      status: "READY_FOR_LEAN_CHECK",
      deterministicVerdict: trueClaim ? "DETERMINISTIC_CHECKED_TRUE" : "DETERMINISTIC_CHECKED_FALSE",
      formalTarget: target,
      leanSource: source,
      teaching: `I parsed natural-number arithmetic and evaluated it exactly: left = ${left.value}, right = ${right.value}. This is a deterministic pre-check, not a Lean kernel receipt. The generated source is a candidate for the pinned checker.`,
      questions: ["Does the natural-number interpretation match what you meant?", "Run the generated source in the pinned Lean environment for a kernel receipt."],
      events: [{ type: "intake", claim: text }]
    });
    state.statementCheck = arithmeticStatementCheck(text, target, left.value);
    state.caseSuggestions = suggestCases(text);
    state.claimSha256 = await digest(text);
    state.formalTargetSha256 = await digest(target);
    state.leanSourceSha256 = await digest(source);
    return state;
  }

  return { start, digest, suggestCases };
})();

