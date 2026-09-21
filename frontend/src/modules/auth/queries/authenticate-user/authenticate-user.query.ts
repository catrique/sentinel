import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type {
  AuthenticateUserRequest,
  AuthenticateUserResponse,
} from './authenticate-user.model';

export class AuthenticateUserQuery implements IQuery<AuthenticateUserResponse> {
  constructor(private readonly credentials: AuthenticateUserRequest) {}

  execute(
    handler: QueriesHandlerService,
  ): Observable<AuthenticateUserResponse> {
    return handler.http.post<AuthenticateUserResponse>(
      '/auth/token',
      this.credentials,
    );
  }
}
