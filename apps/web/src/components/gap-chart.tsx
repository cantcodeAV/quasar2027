"use client";

import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Schemas } from "@/lib/api";
import { percent } from "@/lib/format";

export function GapChart({ gaps }: { gaps: Schemas["SkillGap"][] }) {
  const worst = gaps[0];
  return (
    <figure>
      <div aria-hidden className="overflow-hidden" style={{ height: 60 + gaps.length * 44 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={gaps} layout="vertical" barGap={2} barSize={12} margin={{ left: 8, right: 24 }} accessibilityLayer={false}>
            <CartesianGrid horizontal={false} stroke="#1F2937" />
            <XAxis type="number" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={percent} stroke="#4B5563" tick={{ fill: "#9CA3AF", fontSize: 12 }} tickLine={false} />
            <YAxis type="category" dataKey="skill" width={118} stroke="#4B5563" tick={{ fill: "#F9FAFB", fontSize: 12 }} tickLine={false} />
            <Tooltip formatter={(value) => percent(Number(value))} cursor={{ fill: "#1F2937", opacity: 0.5 }} contentStyle={{ background: "#0B1120", border: "1px solid #4B5563", borderRadius: 8 }} itemStyle={{ color: "#F9FAFB" }} />
            <Legend verticalAlign="top" align="left" height={32} formatter={(text) => <span className="text-muted">{text}</span>} />
            <Bar dataKey="demand" name="Jobs asking for it" fill="#8B5CF6" radius={[0, 4, 4, 0]} isAnimationActive={false} />
            <Bar dataKey="supply" name="Students verified" fill="#0EA5E9" radius={[0, 4, 4, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-2 text-muted">
        {worst && `The widest gap is ${worst.skill}: ${percent(worst.demand)} of jobs ask for it and ${percent(worst.supply)} of students are verified.`}
      </figcaption>
      <div className="sr-only"><table>
        <caption>Skill demand and verified supply</caption>
        <thead><tr><th scope="col">Skill</th><th scope="col">Jobs asking for it</th><th scope="col">Students verified</th></tr></thead>
        <tbody>{gaps.map((g) => <tr key={g.skill}><th scope="row">{g.skill}</th><td>{percent(g.demand)}</td><td>{percent(g.supply)}</td></tr>)}</tbody>
      </table></div>
    </figure>
  );
}
