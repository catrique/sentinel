import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { ServerProcess } from './get-top-processes.model';

export class GetTopProcessesQuery implements IQuery<ServerProcess[]> {
  constructor(private readonly limit = 10) {}

  execute(handler: QueriesHandlerService): Observable<ServerProcess[]> {
    const parameters = new URLSearchParams({ limit: String(this.limit) });
    return handler.http.get<ServerProcess[]>(
      `/server/processes?${parameters.toString()}`,
    );
  }
}
