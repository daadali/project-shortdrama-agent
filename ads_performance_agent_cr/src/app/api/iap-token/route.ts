import { headers } from "next/headers";
import { NextResponse } from "next/server";

export async function GET() {
  const headersList = await headers();
  const token = headersList.get("x-goog-iap-jwt-assertion") || "";
  return NextResponse.json({ token });
}
