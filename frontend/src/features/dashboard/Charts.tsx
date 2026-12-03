// The two dashboard charts (Recharts). Loaded lazily so the chart library isn't in the first download.
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { DepartmentStats, Trends } from "@/api/dashboard";

const axis = { fontSize: 12, fill: "hsl(var(--muted-foreground))" };
const tooltip = { contentStyle: { background: "hsl(var(--popover))", border: "1px solid hsl(var(--border))", borderRadius: 8, color: "hsl(var(--foreground))" } };

export function TrendsChart({ data }: { data: Trends }) {
  const days = data.days.map((d) => ({ ...d, label: new Date(`${d.date}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" }) }));
  return (
    <ResponsiveContainer width="100%" height={240}>
      <LineChart data={days} margin={{ left: -20, right: 8, top: 8 }}>
        <CartesianGrid stroke="hsl(var(--border))" vertical={false} />
        <XAxis dataKey="label" tick={axis} interval="preserveStartEnd" minTickGap={24} />
        <YAxis tick={axis} allowDecimals={false} />
        <Tooltip {...tooltip} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Line type="monotone" dataKey="created" name="Created" stroke="hsl(var(--status-received))" strokeWidth={2} dot={false} />
        <Line type="monotone" dataKey="completed" name="Completed" stroke="hsl(var(--status-approved))" strokeWidth={2} dot={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function DepartmentChart({ data }: { data: DepartmentStats[] }) {
  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={data} margin={{ left: -20, right: 8, top: 8 }}>
        <CartesianGrid stroke="hsl(var(--border))" vertical={false} />
        <XAxis dataKey="department_name" tick={axis} interval={0} />
        <YAxis tick={axis} allowDecimals={false} />
        <Tooltip {...tooltip} cursor={{ fill: "hsl(var(--accent))" }} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="held" name="Held" fill="hsl(var(--status-received))" radius={[4, 4, 0, 0]} />
        <Bar dataKey="overdue" name="Overdue" fill="hsl(var(--status-rejected))" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}
