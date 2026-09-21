import type { Observable } from 'rxjs';

import { httpClientService, type HttpClientService } from '../http/http-client.service';
import type { ICommand } from './command.interface';

export class CommandsHandlerService {
  constructor(public readonly http: HttpClientService) {}

  handle<TResponse>(command: ICommand<TResponse>): Observable<TResponse> {
    return command.execute(this);
  }
}

export const commandsHandler = new CommandsHandlerService(httpClientService);
