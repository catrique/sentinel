import type { Observable } from 'rxjs';

import type { CommandsHandlerService } from './commands-handler.service';

export interface ICommand<TResponse> {
  execute(handler: CommandsHandlerService): Observable<TResponse>;
}
