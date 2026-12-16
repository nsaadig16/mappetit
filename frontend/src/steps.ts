// TheMealDB writes the preparation in many ways ("STEP 1", "1.", "01.Put...", "▢ Mix").
// Returns only the text of each step, because the web numbers them itself.
export function parseSteps(instructions: string): string[] {
  return instructions
    .split("\n")
    .map((line) => line.replace(/^\s*(?:step\s*\d+\s*[.:)\-–]?|\d{1,2}\s*[.)](?!\d)|[▢•*\-–])\s*/i, "").trim())
    .filter((line) => line !== "" && !/^\d{1,2}$/.test(line));
}
