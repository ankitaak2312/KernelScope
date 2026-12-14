import axios from "axios";
import { HOST } from "./api";

export interface Health {
  online: boolean;
  user: string | null; // the account the backend runs as
}

export async function fetchHealth(): Promise<Health> {
  try {
    const res = await axios.get(`http://${HOST}/api/health`, { timeout: 3000 });
    return { online: true, user: res.data.user ?? null };
  } catch {
    return { online: false, user: null };
  }
}
