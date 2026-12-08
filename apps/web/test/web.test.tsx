import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ColumnChart } from "../src/components/charts";
import { DataTable } from "../src/components/Table";
import { withQuery } from "../src/lib/api";
import { addDays, duration, km } from "../src/lib/format";

afterEach(cleanup);

describe("formatting", () => {
  it("durations and distances read naturally", () => {
    expect(duration(null)).toBe("—");
    expect(duration(170)).toBe("3 min");
    expect(duration(3 * 3600 + 5 * 60)).toBe("3 h 05");
    expect(km(640)).toBe("640 m");
    expect(km(12_345)).toBe("12.3 km");
  });
  it("date arithmetic crosses months", () => {
    expect(addDays("2026-11-30", 1)).toBe("2026-12-01");
    expect(addDays("2026-03-01", -1)).toBe("2026-02-28");
  });
  it("query strings drop empty filters", () => {
    expect(withQuery("/flags", { team_id: "", date_from: "2026-11-01", limit: 5, x: null })).toBe("/flags?date_from=2026-11-01&limit=5");
    expect(withQuery("/flags", {})).toBe("/flags");
  });
});

describe("DataTable", () => {
  const rows = [{ id: "a", name: "Amina", n: 3 }, { id: "b", name: "Bola", n: 10 }, { id: "c", name: "Chidi", n: 1 }];
  const cols = [{ header: "Name", accessorKey: "name" }, { header: "Surveys", accessorKey: "n" }];
  it("sorts when a header is clicked and reports row clicks", () => {
    const clicked: string[] = [];
    render(<DataTable data={rows} columns={cols} rowId={(r) => r.id} onRowClick={(r) => clicked.push(r.name)} />);
    const names = () => screen.getAllByRole("row").slice(1).map((r) => r.textContent);
    fireEvent.click(screen.getByText("Surveys"));
    const first = names();
    fireEvent.click(screen.getByText(/Surveys/));
    expect(names()).toEqual([...first].reverse());
    fireEvent.click(screen.getByText("Bola"));
    expect(clicked).toEqual(["Bola"]);
  });
  it("says so when empty", () => {
    render(<DataTable data={[]} columns={cols} empty="No collectors." />);
    expect(screen.getByText("No collectors.")).toBeTruthy();
  });
});

describe("ColumnChart", () => {
  const data = [3, 0, 12, 7].map((v, i) => ({ key: String(i), label: `D${i}`, tip: `Day ${i}`, value: v }));
  it("labels only the peak and the last value, and has a table view", () => {
    const { container } = render(<ColumnChart title="Surveys per day" unit="surveys" data={data} />);
    const texts = [...container.querySelectorAll("svg text")].map((t) => t.textContent);
    expect(texts.filter((t) => t === "12" || t === "7")).toHaveLength(2); // peak + last
    expect(texts).not.toContain("3"); // no number on every column
    fireEvent.click(screen.getByText("Table"));
    expect(screen.getAllByRole("row")).toHaveLength(5);
  });
});

import { diffConfig, humanize } from "../src/pages/admin/Projects";
import { areaTree, newPassword, type Area } from "../src/pages/admin/common";
import { FormPreview } from "../src/pages/admin/Forms";

describe("admin helpers", () => {
  it("stores only settings that differ from the defaults", () => {
    const defaults = { tracking: { moving_interval_s: 10, max_shift_hours: 12 }, flags: { R1: { enabled: true, tolerance_m: 20 } }, offline_days: 7 };
    const edited = { tracking: { moving_interval_s: 15, max_shift_hours: 12 }, flags: { R1: { enabled: false, tolerance_m: 20 } }, offline_days: 7 };
    expect(diffConfig(edited, defaults)).toEqual({ tracking: { moving_interval_s: 15 }, flags: { R1: { enabled: false } } });
    expect(diffConfig(defaults, defaults)).toBeUndefined();
  });
  it("turns config keys into readable labels", () => {
    expect(humanize("moving_interval_s")).toBe("Moving interval (s)");
    expect(humanize("walking_speed_kmh")).toBe("Walking speed (km/h)");
    expect(humanize("base_min_days")).toBe("Base min days");
  });
  it("orders areas as a tree, children under parents", () => {
    const a = (id: string, parent: string | null, name: string, level: Area["level"]): Area => ({ id, parent_id: parent, name, level, code: id });
    const tree = areaTree([a("w2", "l1", "Zeta ward", "ward"), a("l1", "s", "AMAC", "lga"), a("s", null, "FCT", "state"), a("w1", "l1", "Alpha ward", "ward")]);
    expect(tree.map((t) => `${t.depth}:${t.area.name}`)).toEqual(["0:FCT", "1:AMAC", "2:Alpha ward", "2:Zeta ward"]);
    // A parent outside the user's scope: the area becomes a root.
    expect(areaTree([a("w1", "hidden", "Ward", "ward")])[0]?.depth).toBe(0);
  });
  it("makes readable passwords", () => {
    const p = newPassword();
    expect(p).toHaveLength(12);
    expect(p).not.toMatch(/[0O1lI]/);
  });
  it("previews a form's questions with skip logic", () => {
    render(<FormPreview schema={{ id_string: "s", version: "1", title: "S", fields: [
      { type: "select_one", name: "consent", label: "Consent?", required: "yes", choices: [{ name: "yes", label: "Yes" }, { name: "no", label: "No" }] },
      { type: "group", name: "hh", label: "Household", relevant: "${consent} = 'yes'", children: [{ type: "integer", name: "n", label: "People" }] },
    ] }} />);
    expect(screen.getByText("2 questions")).toBeTruthy();
    expect(screen.getByText("Yes · No")).toBeTruthy();
    expect(screen.getByText("${consent} = 'yes'")).toBeTruthy();
  });
});

describe("assignments lasso", () => {
  it("picks points inside a ring and not outside", async () => {
    const { inRing } = await import("../src/pages/Assign");
    const sq = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]];
    expect(inRing(0.5, 0.5, sq)).toBe(true);
    expect(inRing(1.5, 0.5, sq)).toBe(false);
    const ell = [[0, 0], [2, 0], [2, 1], [1, 1], [1, 2], [0, 2], [0, 0]];
    expect(inRing(1.5, 1.5, ell)).toBe(false);
    expect(inRing(0.5, 1.5, ell)).toBe(true);
  });
});
