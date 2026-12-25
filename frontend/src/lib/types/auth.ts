export type Provider = 'google' | 'github';

export type Profile = {
  pk: string;
  email: string;
  username: string;
  display_name: string;
  bio: string;
  avatar_url: string | null;
  avatar_initials: string;
  role: 'USER' | 'MODERATOR' | 'ADMIN';
};

export type ProfileChanges = Pick<Profile, 'display_name' | 'bio' | 'avatar_url'>;
export type AuthMode = 'login' | 'register' | 'forgot' | 'reset' | 'verify';
