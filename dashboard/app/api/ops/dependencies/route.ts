import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET() {
  const base = process.env.API_INTERNAL_URL;
  const token = process.env.OPS_API_TOKEN;
  if (!base || !token) {
    return NextResponse.json({ detail: "Dashboard API configuration is missing" }, { status: 503 });
  }
  try {
    const upstream = await fetch(new URL("/ops/dependencies", base), {
      headers: { "X-Ops-Token": token },
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    const body = await upstream.json();
    return NextResponse.json(body, { status: upstream.status });
  } catch {
    return NextResponse.json({ detail: "Operations API is unavailable" }, { status: 502 });
  }
}
