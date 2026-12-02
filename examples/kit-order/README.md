# How many packs should we order?

> We need 120 usable kits for an event. We have 9 usable kits. A pack contains 18. One sixth are unusable. How many packs should we order?

The first question for the organizer is what “one sixth” means. If exactly three kits per pack are unusable, we can give a minimum. If one sixth is only a historical average, the same arithmetic gives an expected yield. A guaranteed order or a service-level target needs more information about losses.

## The decision under the fixed-loss assumption

Each pack adds **15 usable kits**. We need another 111. Seven packs bring the total to **114**, six short. Eight bring it to **129**, nine to spare. **Order eight packs.** Each additional pack adds a positive number of kits, so testing the largest insufficient order and the next one establishes the minimum.

| Question | Calculation in usable kits | Saved tool response |
| --- | --- | --- |
| How many kits can we use per pack? | 18 × (1 − 1/6) = 15 | [Yield](yield-per-pack.json) |
| Would seven packs cover 120? | 9 + 7 × 15 − 120 = −6 | [Shortfall](seven-packs.json) |
| Would eight packs cover 120? | 9 + 8 × 15 − 120 = 9 | [Surplus](eight-packs.json) |
| Suppose attendance rises to 130. Would eight suffice? | 9 + 8 × 15 − 130 = −1 | [Changed target](changed-goal-eight-packs.json) |
| How many for 130? | 9 + 9 × 15 − 130 = 14 | [Nine packs](changed-goal-nine-packs.json) |

All five links are exact arithmetic receipts produced and replayed through the public MathCase 1.2.0 service. The equality giving a shortfall correctly returns `ARITHMETIC_TRUE`. Its **negative result** is what tells you seven packs are insufficient. The tool checks the arithmetic. The fixed-loss assumption comes from the organizer and the minimum follows from adding 15 usable kits per pack.

## Try it with your numbers

[Open the kit-order board](https://darthceltic.github.io/mathcase/visitor/kit-order.html). Confirm the per-pack loss is fixed and choose **Check order**. Change the target to 130 and check again. The minimum goes from 8 to 9 packs. The new result shows whether one fewer pack would suffice and gives you a link to replay.

With [MathCase MCP 1.4 or newer](../../docs/hosted-mcp.md), call the generic checker with these arguments:

```json
{
  "case_id": "kit-order",
  "inputs": {
    "target_kits": 120,
    "on_hand_kits": 9,
    "kits_per_pack": 18,
    "unusable_per_pack": 3,
    "loss_assumption": "fixed-per-pack"
  }
}
```

Use the result's board link to check and edit it in a browser. To replay in MCP, pass the whole `data.receipt` as `packet` to `mathcase_replay`. A historical average alone cannot justify a guarantee.

The following prompt also works with the older arithmetic checker.

Paste this into a chat with the [MathCase connector](../../docs/hosted-mcp.md).

> Use MathCase. I have 9 usable kits, need 120, and can buy packs of 18. One sixth per pack are unusable. Show me what assumption makes a minimum possible. Calculate the smallest order and check one pack fewer with the exact arithmetic tool. Show each calculation in kits and return its original receipt. Then change the target to 130 and tell me what changes. If your connector cannot run the check, say which step remains unchecked.

## Replay a receipt without an AI account

From a MathCase checkout, run the command below with Python 3.11 or newer. It uses the standard library and works offline. To replay a different row, substitute its filename.

```sh
python -B -m mathcase.connect.receipt_tools examples/kit-order/seven-packs.json
```

The result is `RECEIPT_VERIFIED`. In a copy of the file, change `left` from `"-6"` to `"6"`. Replaying the copy exits 1 with `ARITHMETIC_RECEIPT_MISMATCH`.
