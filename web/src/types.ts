export interface User {
    id: number
    email: string
    name: string
  }
  
  export interface TokenResponse {
    access_token: string
    token_type: string
  }
  
  export interface EventItem {
    id: number
    title: string
    description: string
    event_date: string
    invite_code: string
    owner_id: number
    participants_count: number
    kind: 'vote' | 'wheel'
    movie_limit: number
    spin_seconds: number
    countdown_seconds: number
    wheel_mode: 'classic' | 'elimination'
    start_mode: 'manual' | 'idle' | 'scheduled'
    idle_minutes: number
    spin_at: string | null
  }
  
  export interface EventDetail extends EventItem {
    participants: User[]
  }

  export interface Movie {
    id: number
    event_id: number
    title: string
    genre: string
    poster_url: string | null
    added_by: number
  }
  
  export interface MovieResult extends Movie {
    votes: number
  }
  
  export interface Results {
    total_votes: number
    my_vote_movie_id: number | null
    winner: MovieResult | null
    tie: boolean
    movies: MovieResult[]
  }

  export type WheelPhase = 'collecting' | 'countdown' | 'spinning' | 'between' | 'finished'

  export interface WheelMovie {
    id: number
    title: string
    genre: string
    poster_url: string | null
    added_by: number
    eliminated: boolean
  }
  
  export interface WheelSpin {
    round_no: number
    movie_id: number
    sectors: number[]
    started_at: string
    duration_ms: number
    turns: number
    sector_offset: number
  }
  
  export interface WheelSettings {
    movie_limit: number
    spin_seconds: number
    countdown_seconds: number
    wheel_mode: 'classic' | 'elimination'
    start_mode: 'manual' | 'idle' | 'scheduled'
    idle_minutes: number
  }

  export interface WheelState {
    server_time: string
    settings: WheelSettings
    phase: WheelPhase
    countdown_to: string | null
    spin_at: string | null
    movies: WheelMovie[]
    spins: WheelSpin[]
    winner_id: number | null
    locked: boolean
    can_add: boolean
    my_count: number
    limit: number | null
  }