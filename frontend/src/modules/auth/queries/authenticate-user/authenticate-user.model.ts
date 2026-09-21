export interface AuthenticateUserRequest {
  username: string;
  password: string;
}

export interface AuthenticateUserResponse {
  access_token: string;
  token_type: 'bearer';
}
