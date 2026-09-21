import { Info, LockKeyhole } from 'lucide-react';
import { PageContainer } from '../../../../shared/components/PageContainer/PageContainer';
import { settingsMock } from '../../mocks/settings.mock';
import { SettingsSection } from '../../components/SettingsSection/SettingsSection';
import styles from './SettingsPage.module.css';

export function SettingsPage() {
  return (
    <PageContainer
      title='Configurações'
      description='Identidade do servidor, políticas de acesso e integrações.'
      action={
        <span className={styles.readonly}>
          <LockKeyhole size={13} />
          Somente leitura
        </span>
      }
    >
      <div className={styles.info}>
        <Info size={17} aria-hidden='true' />
        <p>
          As configurações serão carregadas pelo servidor através do{' '}
          <code>.env</code> e <code>apps.yml</code>.
        </p>
      </div>
      {settingsMock.map((group) => (
        <SettingsSection key={group.title} {...group} />
      ))}
    </PageContainer>
  );
}
