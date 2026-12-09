export interface User {
  id: number;
  username: string;
  email: string;
}

export interface Capsule {
  id: string;
  title: string;
  content: string | null;
  open_at: string;
  created_at: string;
  updated_at: string;
  is_opened: boolean;
  seconds_remaining: number;
  server_time: string;
}

export interface CapsulePayload {
  title: string;
  content: string;
  open_at: string;
}
