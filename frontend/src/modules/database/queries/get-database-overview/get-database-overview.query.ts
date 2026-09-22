import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseOverview } from './get-database-overview.model';

export class GetDatabaseOverviewQuery implements IQuery<DatabaseOverview> {
  execute(handler: QueriesHandlerService): Observable<DatabaseOverview> {
    return handler.http.get<DatabaseOverview>('/database/overview');
  }
}
