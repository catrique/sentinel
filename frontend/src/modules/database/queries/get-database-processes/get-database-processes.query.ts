import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseProcesses } from './get-database-processes.model';

export class GetDatabaseProcessesQuery implements IQuery<DatabaseProcesses> {
  execute(handler: QueriesHandlerService): Observable<DatabaseProcesses> {
    return handler.http.get<DatabaseProcesses>('/database/processes');
  }
}
