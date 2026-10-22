import type { Observable } from 'rxjs';
import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { DatabaseQueryDigestDetail } from '../get-database-query-digests/get-database-query-digests.model';

export class GetDatabaseQueryDigestDetailQuery implements IQuery<DatabaseQueryDigestDetail> {
  constructor(private readonly digest: string) {}

  execute(handler: QueriesHandlerService): Observable<DatabaseQueryDigestDetail> {
    return handler.http.get<DatabaseQueryDigestDetail>(`/database/query-digests/${encodeURIComponent(this.digest)}`);
  }
}
