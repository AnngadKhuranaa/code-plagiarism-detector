const integer = new Intl.NumberFormat("en");

export const count = (n: number): string => integer.format(n);

/** 0.8734 -> "87%". Whole percents: more digits would imply false precision. */
export const percent = (score: number | null | undefined): string =>
  score === null || score === undefined ? "—" : `${Math.round(score * 100)}%`;

export const dateTime = (iso: string): string =>
  new Date(iso).toLocaleString("en", { dateStyle: "medium", timeStyle: "short" });

export const bytes = (n: number): string =>
  n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;

export const LANGUAGE_LABEL = { CPP: "C++", PYTHON: "Python", JAVA: "Java" } as const;
