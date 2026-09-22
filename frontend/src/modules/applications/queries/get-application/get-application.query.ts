import type { Observable } from 'rxjs';

import type { IQuery } from '../../../../shared/networking/queries/query.interface';
import type { QueriesHandlerService } from '../../../../shared/networking/queries/queries-handler.service';
import type { ApplicationDetail } from './get-application.model';

export class GetApplicationQuery implements IQuery<ApplicationDetail> {
  constructor(private readonly applicationId: string) {}

  execute(handler: QueriesHandlerService): Observable<ApplicationDetail> {
    return handler.http.get<ApplicationDetail>(
      `/applications/${encodeURIComponent(this.applicationId)}`,
    );
  }
}
