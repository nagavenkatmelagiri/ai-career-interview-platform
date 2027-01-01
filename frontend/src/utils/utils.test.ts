import { describe, expect, test } from "vitest";
import { ApiError } from "../api/errors";
import { listStaleTime, pollInterval } from "../api/polling";
import { job, listGap, match } from "../test/data";
import { formatFileSize, formatMonths, formatPoints } from "./format";
import { latestPerJob, summarizeGaps } from "./gaps";
import { average, bestMatch, countByCategory } from "./summary";
import { checkEmail, checkJobText, checkNewPassword, checkResumeFile, MAX_FILE_BYTES } from "./validation";

test("averages and the best match ignore missing scores", () => {
  expect(average([])).toBeNull();
  expect(average([null, null])).toBeNull();
  expect(average([null, 0, 50])).toBe(25);
  expect(average([72.67, 10, 10])).toBe(30.89);
  expect(bestMatch([match("1", { overall_score: null })])).toBeNull();
  expect(bestMatch([match("1", { overall_score: null }), match("2", { overall_score: 0 }), match("3", { overall_score: 9 })])?.analysis_id).toBe("3");
  expect(countByCategory([{ category: "A" }, { category: "B" }, { category: "B" }])).toEqual([["B", 2], ["A", 1]]);
});

describe("validation mirrors the backend", () => {
  const file = (name: string, size: number) => Object.defineProperty(new File([], name), "size", { value: size });

  test.each([
    ["cv.pdf", 10, undefined],
    ["cv.DOCX", MAX_FILE_BYTES, undefined],
    ["cv.pdf", MAX_FILE_BYTES + 1, "This file is larger than 5 MB."],
    ["cv.pdf", 0, "This file is empty."],
    ["cv.txt", 10, "Choose a PDF or DOCX file."],
  ])("file %s of %i bytes", (name, size, expected) => {
    expect(checkResumeFile(file(name, size))).toBe(expected);
  });

  test("job text", () => {
    expect(checkJobText("a".repeat(50))).toBeUndefined();
    expect(checkJobText("a".repeat(49) + " 123 --- ")).toContain("too short");
    expect(checkJobText("a".repeat(20_001))).toContain("20,000");
    expect(checkJobText("क".repeat(50))).toBeUndefined(); // Letters of any language count.
  });

  test("email and password", () => {
    expect(checkEmail(" asha@example.com ")).toBeUndefined();
    expect(checkEmail("asha@example")).toBeDefined();
    expect(checkNewPassword("kites-are-fun")).toBeUndefined();
    expect(checkNewPassword("short")).toBeDefined();
    expect(checkNewPassword("1234567890")).toBeDefined();
  });
});

describe("polling", () => {
  const waiting = { ...job, status: "PENDING" as const, ready_to_match: false };
  const failed = { ...waiting, status: "FAILED" as const };

  test("stops when everything is finished, failed or gone", () => {
    expect(pollInterval([job, failed], 1, null)).toBe(false);
    expect(pollInterval([], 1, null)).toBe(false);
    expect(pollInterval([waiting], 1, new ApiError("Not found.", 404))).toBe(false);
  });

  test("waits half a minute after too many requests, instead of stopping", () => {
    expect(pollInterval([waiting], 1, new ApiError("Too many attempts.", 429))).toBe(30_000);
  });

  test("continues while something is waiting, and slows down", () => {
    expect(pollInterval([job, waiting], 1, null)).toBe(1_500);
    expect(pollInterval([waiting], 50, null)).toBe(5_000);
    expect(pollInterval([waiting], 1, new ApiError("Offline"))).toBe(1_500);
    // The text is read, but the skills are not ready yet.
    expect(pollInterval([{ ...waiting, status: "COMPLETED" }], 1, null)).toBe(1_500);
  });
});

test("a list with unfinished items is never treated as up to date", () => {
  const list = (ready_to_match: boolean) => ({ count: 1, next: null, previous: null, results: [{ ...job, ready_to_match }] });
  expect(listStaleTime({ state: { data: list(false) } })).toBe(0);
  expect(listStaleTime({ state: { data: list(true) } })).toBeGreaterThan(0);
});

describe("skill gaps", () => {
  test("counts jobs, joins equal choices and puts required gaps first", () => {
    const gaps = summarizeGaps([
      match("1", { gaps: [listGap(["React", "Angular"], true, ["Vue.js"]), listGap(["Docker"], false)] }),
      match("2", { gaps: [listGap(["Angular", "React"], false), listGap(["Docker"], false)] }),
      match("3", { gaps: [listGap(["Go"], true)] }),
    ]);
    expect(gaps.map((gap) => [gap.skill, gap.requiredBy.length, gap.preferredBy.length])).toEqual([
      ["React or Angular", 1, 1], ["Go", 1, 0], ["Docker", 0, 2],
    ]);
    expect(gaps[0].relatedSkills).toEqual(["Vue.js"]);
  });

  test("uses only the latest match of each job", () => {
    const matches = [match("new", { job_id: "j" }), match("other"), match("old", { job_id: "j" })];
    expect(latestPerJob(matches).map((item) => item.analysis_id)).toEqual(["new", "other"]);
  });
});

test("formatting", () => {
  expect(formatPoints(0)).toBe("0");
  expect(formatPoints(null)).toBe("Not assessed");
  expect([formatMonths(67), formatMonths(12), formatMonths(1)]).toEqual(["5 years 7 months", "1 year", "1 month"]);
  expect([formatFileSize(300), formatFileSize(54_283), formatFileSize(2_621_440)]).toEqual(["1 KB", "53 KB", "2.5 MB"]);
});
