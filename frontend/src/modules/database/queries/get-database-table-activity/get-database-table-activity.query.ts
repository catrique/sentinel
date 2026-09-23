import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseTableActivity, DatabaseTableActivityParameters } from './get-database-table-activity.model';

export class GetDatabaseTableActivityQuery implements IQuery<DatabaseTableActivity> {
  constructor(private readonly parameters: DatabaseTableActivityParameters = {}) {}

  execute(handler: QueriesHandlerService): Observable<DatabaseTableActivity> {
    const query = new URLSearchParams({
      sort: this.parameters.sort ?? 'operations',
      direction: this.parameters.direction ?? 'desc',
      page: String(this.parameters.page ?? 1),
      page_size: String(this.parameters.pageSize ?? 25),
    });
    if (this.parameters.search) query.set('search', this.parameters.search);
    if (this.parameters.schema) query.set('schema', this.parameters.schema);
    return handler.http.get<DatabaseTableActivity>(`/database/table-activity?${query}`);
  }
}
