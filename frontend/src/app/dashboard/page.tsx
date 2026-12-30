import { redirect } from "next/navigation";

// The flow view is the landing page.
export default function DashboardPage() {
  redirect("/dashboard/flow");
}
