import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { JobCard } from "../components/Matrix";
import { answerParts, roleName, scoreBand, shortTitle } from "../lib/text";
import type { JobFit } from "../types";

const job: JobFit = {
  job_id: "job-1",
  title: "Helios Digital Health - Forward Deployed Engineer",
  filename: "helios.md",
  overall: 58,
  skill_coverage: 0.53,
  experience_alignment: 0.4,
  matched: [],
  gaps: [
    {
      name: "FHIR",
      section: "requirements",
      resume_chunk_id: null,
      resume_excerpt: null,
      job_chunk_id: "job-1:2",
      job_excerpt: "Familiarity with HL7 and FHIR.",
    },
  ],
  extras: [],
  experience: null,
};

describe("score bands", () => {
  it("splits the matrix into three bands", () => {
    expect(scoreBand(72)).toBe("high");
    expect(scoreBand(45)).toBe("mid");
    expect(scoreBand(44)).toBe("low");
  });
});

describe("job titles", () => {
  it("splits company and role on a spaced hyphen or an em dash", () => {
    for (const title of [
      "Helios Digital Health - Forward Deployed Engineer",
      "Helios Digital Health \u2014 Forward Deployed Engineer",
      "Helios Digital Health\u2014Forward Deployed Engineer",
    ]) {
      expect(shortTitle(title)).toBe("Helios Digital Health");
      expect(roleName(title)).toBe("Forward Deployed Engineer");
    }
  });

  it("keeps hyphenated words and plain titles whole", () => {
    expect(shortTitle("Acme - Full-Stack Engineer")).toBe("Acme");
    expect(roleName("Acme - Full-Stack Engineer")).toBe("Full-Stack Engineer");
    expect(shortTitle("Full-Stack Engineer")).toBe("Full-Stack Engineer");
    expect(roleName("Full-Stack Engineer")).toBe("Full-Stack Engineer");
  });
});

describe("answer citations", () => {
  it("numbers repeated passages once", () => {
    const cites = answerParts("Python [c:a:0] and again [c:a:0] plus [c:b:1].").filter(
      (part) => part.type === "cite",
    );
    expect(cites.map((part) => (part.type === "cite" ? part.n : 0))).toEqual([1, 1, 2]);
  });
});

describe("job card", () => {
  it("opens a gap from the chip", () => {
    const onOpenSkill = vi.fn();
    render(
      <JobCard
        job={job}
        index={0}
        onOpenSkill={onOpenSkill}
        onOpenExperience={vi.fn()}
        onAsk={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "FHIR" }));
    expect(onOpenSkill).toHaveBeenCalledWith(job, job.gaps[0], "gap");
    expect(screen.getByText("58")).toBeTruthy();
  });
});
