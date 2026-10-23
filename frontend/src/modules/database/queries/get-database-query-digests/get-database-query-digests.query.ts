import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseQueryDigestParameters, DatabaseQueryDigests } from './get-database-query-digests.model';

export class GetDatabaseQueryDigestsQuery implements IQuery<DatabaseQueryDigests> {
  constructor(private readonly parameters: DatabaseQueryDigestParameters = {}) {}

  execute(handler: QueriesHandlerService): Observable<DatabaseQueryDigests> {
    const query = new URLSearchParams({
      sort: this.parameters.sort ?? 'average_ms',
      direction: this.parameters.direction ?? 'desc',
      page: String(this.parameters.page ?? 1),
      page_size: String(this.parameters.pageSize ?? 25),
      errors_only: String(this.parameters.errorsOnly ?? false),
    });
    if (this.parameters.search) query.set('search', this.parameters.search);
    if (this.parameters.schema) query.set('schema', this.parameters.schema);
    return handler.http.get<DatabaseQueryDigests>(`/database/query-digests?${query}`);
  }
}
