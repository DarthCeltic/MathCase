"use strict";

// A tiny browser-side companion to the MCP pipeline. It deliberately supports
// the same conservative arithmetic language and start() never sends claim text
// over the network. General language stays a teaching/review step. askHost() is
// the one network call, made only when a visitor presses "Ask the MathCase
// host"; it returns what the host's plain-question door answered, unchanged.
window.MathCasePipeline = (() => {
  const equality = /^\s*(?:what\s+is|show\s+that|prove\s+that|check\s+whether)?\s*(.*?)\s*(?:=|equals|is\s+equal\s+to)\s*(.*?)\s*[.?]?\s*$/iu;
  const expressionQuestion = /^\s*(?:what\s+is|calculate|compute|evaluate)\s+([0-9\s()+*^./-]+)\s*[?!.]?\s*$/iu;
  const suggestionStopWords = new Set(["about", "after", "before", "check", "does", "from", "have", "into", "that", "this", "what", "with", "your"]);

  function gcd(a, b) {
    a = a < 0n ? -a : a;
    b = b < 0n ? -b : b;
    while (b !== 0n) [a, b] = [b, a % b];
    return a || 1n;
  }

  function rational(numerator, denominator = 1n) {
    if (denominator === 0n) throw new Error("division-by-zero");
    if (denominator < 0n) [numerator, denominator] = [-numerator, -denominator];
    const divisor = gcd(numerator, denominator);
    const value = { numerator: numerator / divisor, denominator: denominator / divisor };
    if (value.numerator < -(10n ** 100n) || value.numerator > 10n ** 100n || value.denominator > 10n ** 100n) {
      throw new Error("number-limit");
    }
    return value;
  }

  function add(left, right) { return rational(left.numerator * right.denominator + right.numerator * left.denominator, left.denominator * right.denominator); }
  function subtract(left, right) { return rational(left.numerator * right.denominator - right.numerator * left.denominator, left.denominator * right.denominator); }
  function multiply(left, right) { return rational(left.numerator * right.numerator, left.denominator * right.denominator); }
  function divide(left, right) { return rational(left.numerator * right.denominator, left.denominator * right.numerator); }
  function negate(value) { return rational(-value.numerator, value.denominator); }
  function decimalValue(token) {
    const negative = token.startsWith("-");
    const unsigned = negative || token.startsWith("+") ? token.slice(1) : token;
    const pieces = unsigned.split(".");
    const whole = pieces[0] || "0";
    const fraction = pieces[1] || "";
    const numerator = BigInt((whole + fraction) || "0") * (negative ? -1n : 1n);
    return rational(numerator, 10n ** BigInt(fraction.length));
  }

  function formatRational(value) {
    return value.denominator === 1n ? String(value.numerator) : `${value.numerator}/${value.denominator}`;
  }

  function cleanExpression(text) {
    let value = String(text || "").trim();
    if (value.endsWith("?")) value = value.slice(0, -1).trim();
    if (!value.endsWith("...") && !value.endsWith("!") && value.endsWith(".") && !value.endsWith("..")) {
      value = value.slice(0, -1).trim();
    }
    return value;
  }

  function tokens(text) {
    const compact = cleanExpression(text).replace(/\s+/gu, "");
    if (!compact || compact.length > 240 || !/^[0-9()+*/^.\-]+$/u.test(compact)) return null;
    const result = [];
    let index = 0;
    while (index < compact.length) {
      const digit = compact.slice(index).match(/^\d+/u);
      if (digit) {
        let token = digit[0];
        index += digit[0].length;
        if (compact[index] === ".") {
          const fraction = compact.slice(index + 1).match(/^\d+/u);
          if (!fraction) return null;
          token += `.${fraction[0]}`;
          index += fraction[0].length + 1;
        }
        result.push(token);
        continue;
      }
      if (compact[index] === "." && /^\.\d+/u.test(compact.slice(index))) {
        const fraction = compact.slice(index + 1).match(/^\d+/u)[0];
        result.push(`.${fraction}`);
        index += fraction.length + 1;
        continue;
      }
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
      if (peek() === "+" || peek() === "-") {
        const sign = values[index++];
        const value = primary();
        return sign === "-" ? negate(value) : value;
      }
      if (peek() === "(") {
        index++;
        const value = additive();
        if (peek() !== ")") throw new Error("paren");
        index++;
        return value;
      }
      if (!/^(?:\d+(?:\.\d+)?|\.\d+)$/u.test(peek() || "")) throw new Error("number");
      return decimalValue(values[index++]);
    };
    const power = () => {
      const left = primary();
      if (peek() !== "^") return left;
      index++;
      const exponent = power();
      if (exponent.denominator !== 1n || exponent.numerator < -100n || exponent.numerator > 100n) throw new Error("power-limit");
      if (left.numerator === 0n && exponent.numerator < 0n) throw new Error("division-by-zero");
      let value = rational(1n);
      const count = exponent.numerator < 0n ? -exponent.numerator : exponent.numerator;
      for (let step = 0n; step < count; step++) value = multiply(value, left);
      return exponent.numerator < 0n ? divide(rational(1n), value) : value;
    };
    const multiplicative = () => {
      let value = power();
      while (peek() === "*" || peek() === "/") {
        const operator = values[index++];
        value = operator === "*" ? multiply(value, power()) : divide(value, power());
      }
      return value;
    };
    function additive() {
      let value = multiplicative();
      while (peek() === "+" || peek() === "-") {
        const operator = values[index++];
        value = operator === "+" ? add(value, multiplicative()) : subtract(value, multiplicative());
      }
      return value;
    }
    try {
      const value = additive();
      if (index !== values.length) return null;
      return {
        value,
        compact: values.join(""),
        domain: value.denominator === 1n && value.numerator >= 0n && !values.some((token) => token.includes(".")) ? "Nat" : "Rat",
      };
    } catch { return null; }
  }

  async function digest(text) {
    const bytes = new TextEncoder().encode(text);
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    return Array.from(hash, (byte) => byte.toString(16).padStart(2, "0")).join("");
  }

  function arithmeticStatementCheck(originalWords, formalTarget, leftValue) {
    const left = formatRational(leftValue);
    return {
      schema: "mathcase-statement-check-v1",
      status: "MACHINE_TYPED_MATCH_HUMAN_REVIEW_PENDING",
      control_status: "PASS_TRUE_AND_FALSE",
      original_words: originalWords,
      formal_statement: formalTarget,
      domain: formalTarget.includes(": Rat") ? "Rat" : "Nat",
      assumptions: [`The browser pre-check uses the small exact ${formalTarget.includes(": Rat") ? "rational" : "natural-number"} arithmetic grammar.`],
      checker: "browser-exact-arithmetic-precheck-v2",
      evidence: "deterministic_precheck_only",
      review: {
        machine: "MathCase browser parser and exact integer evaluation",
        human: "PENDING",
        note: "These controls check typed examples; they do not prove semantic equivalence between English and the formal statement."
      },
      controls: {
        positive: { label: "typed equality is true", inputs: { claim: `${left} = ${left}` }, verdict: "ARITHMETIC_TRUE" },
        changed: { label: "changed right side is false", inputs: { claim: `${left} = ${formatRational(add(leftValue, rational(1n)))}` }, verdict: "ARITHMETIC_FALSE" }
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
    const domain = left.domain === "Nat" && right.domain === "Nat" ? "Nat" : "Rat";
    const leanValue = (parsed) => domain === "Nat"
      ? formatRational(parsed.value)
      : `(${formatRational(parsed.value)} : Rat)`;
    const target = `(${leanValue(left)}) = (${leanValue(right)})`;
    const trueClaim = left.value.numerator === right.value.numerator && left.value.denominator === right.value.denominator;
    const source = `import Mathlib\n\ntheorem mathcase_pipeline_claim : ${target} := by\n  ${trueClaim ? "norm_num" : "-- norm_num should reject this false target"}\n`;
    const state = decorate(text, {
      schema: "mathcase-plain-pipeline-v1",
      claim: text,
      status: "READY_FOR_LEAN_CHECK",
      deterministicVerdict: trueClaim ? "DETERMINISTIC_CHECKED_TRUE" : "DETERMINISTIC_CHECKED_FALSE",
      formalTarget: target,
      leanSource: source,
      teaching: `I parsed exact ${domain === "Nat" ? "natural-number" : "rational"} arithmetic and evaluated it exactly: left = ${formatRational(left.value)}, right = ${formatRational(right.value)}. This is a deterministic pre-check, not a Lean kernel receipt. The generated source is a candidate for the pinned checker.`,
      questions: [`Does the ${domain === "Nat" ? "natural-number" : "rational"} interpretation match what you meant?`, "Run the generated source in the pinned Lean environment for a kernel receipt."],
      events: [{ type: "intake", claim: text }]
    });
    state.statementCheck = arithmeticStatementCheck(text, target, left.value);
    state.caseSuggestions = suggestCases(text);
    state.claimSha256 = await digest(text);
    state.formalTargetSha256 = await digest(target);
    state.leanSourceSha256 = await digest(source);
    return state;
  }

  const HOST_ENDPOINT = "https://mathcase-mcp.onrender.com/mcp";
  const HOST_SCHEMA = "mathcase-plain-question-v1";
  const REPLAY_COMMAND = "python scripts/mathcase_case_cli.py replay";

  function hostFailure(code, message) {
    const error = new Error(message);
    error.code = code;
    return error;
  }

  // Ask the public host one plain question. The answer, the working, the limit
  // and the receipt are the host's own fields; nothing is added or reworded
  // here. A host that does not answer, or answers in another shape, is an
  // error, never an invented answer.
  async function askHost(question, options = {}) {
    const text = String(question || "").trim();
    if (!text) throw hostFailure("QUESTION_EMPTY", "Write a question first.");
    const fetchImpl = options.fetch || globalThis.fetch;
    const endpoint = options.endpoint || HOST_ENDPOINT;
    let response;
    try {
      response = await fetchImpl(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Accept": "application/json, text/event-stream" },
        body: JSON.stringify({
          jsonrpc: "2.0", id: 1, method: "tools/call",
          params: { name: "mathcase_plain_question", arguments: { claim: text } }
        }),
        signal: options.signal
      });
    } catch (error) {
      if (error && error.name === "AbortError") throw hostFailure("HOST_TIMEOUT", "The host did not answer in time. A sleeping free host can take up to a minute; try again.");
      throw hostFailure("HOST_UNREACHABLE", "The MathCase host could not be reached. Nothing was checked.");
    }
    if (!response.ok) throw hostFailure("HOST_HTTP_" + response.status, "The MathCase host answered with an error (" + response.status + "). Nothing was checked.");
    let message;
    try { message = await response.json(); } catch (error) { throw hostFailure("HOST_REPLY_UNREADABLE", "The host's reply could not be read. Nothing was checked."); }
    if (message && message.error) throw hostFailure("HOST_REFUSED", "The host refused the request: " + String(message.error.message || "no reason given") + ".");
    const result = message && message.result;
    const data = result && result.structuredContent && result.structuredContent.data;
    if (!data || data.schema !== HOST_SCHEMA || typeof data.answer_sentence !== "string") {
      throw hostFailure("HOST_REPLY_UNEXPECTED", "The host replied in a form this page does not recognise. Nothing was checked.");
    }
    const receipt = data.receipt && typeof data.receipt === "object" ? data.receipt : null;
    const sha = receipt && typeof data.receipt_sha256 === "string" ? data.receipt_sha256 : "";
    const fileName = sha ? "mathcase-receipt-" + sha.slice(0, 12) + ".json" : "";
    return {
      question: text,
      answerSentence: data.answer_sentence,
      howWorked: Array.isArray(data.how_worked) ? data.how_worked.map(String) : [],
      notChecked: typeof data.not_checked === "string" ? data.not_checked : "",
      status: typeof data.status === "string" ? data.status : "",
      questions: Array.isArray(data.questions) ? data.questions.map(String) : [],
      receipt,
      receiptText: receipt ? JSON.stringify(receipt, null, 2) + "\n" : "",
      receiptSha256: sha,
      receiptFileName: fileName,
      replayCommand: receipt ? REPLAY_COMMAND + " " + fileName : ""
    };
  }

  return { start, digest, suggestCases, askHost, HOST_ENDPOINT };
})();

