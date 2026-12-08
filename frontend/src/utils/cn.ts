/**
 * Lightweight class name merging utility with zero external dependencies.
 *
 * Behavior:
 * - Accepts strings, numbers, arrays (nested arbitrarily), and plain record
 *   objects whose truthy keys are included.
 * - Filters out `false`, `null`, `undefined`, `""`, and `0`.
 *
 * Limitations:
 * - Unlike `tailwind-merge`, this utility does not parse or deduplicate
 *   conflicting Tailwind utility classes (e.g., passing both `px-2` and `px-4`
 *   keeps both in order). Components should select mutually exclusive variant
 *   classes internally and reserve `className` for additive overrides.
 */
export type ClassValue =
  | string
  | number
  | boolean
  | null
  | undefined
  | ClassValue[]
  | { [key: string]: boolean | null | undefined };

function appendValue(out: string[], value: ClassValue): void {
  if (!value) return;

  if (typeof value === "string" || typeof value === "number") {
    const str = String(value).trim();
    if (str) out.push(str);
    return;
  }

  if (Array.isArray(value)) {
    for (let i = 0; i < value.length; i += 1) {
      appendValue(out, value[i]);
    }
    return;
  }

  if (typeof value === "object") {
    const keys = Object.keys(value);
    for (let i = 0; i < keys.length; i += 1) {
      const key = keys[i];
      if (value[key]) {
        out.push(key);
      }
    }
  }
}

export function cn(...inputs: ClassValue[]): string {
  const classes: string[] = [];
  for (let i = 0; i < inputs.length; i += 1) {
    appendValue(classes, inputs[i]);
  }
  return classes.join(" ");
}
