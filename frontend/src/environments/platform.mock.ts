interface PlatformPreview {
  environment: string;
  nodeName: string;
}

// Identidade demonstrativa: ainda não existe uma Query de configuração do servidor.
export const platformMock: PlatformPreview = {
  environment: 'production',
  nodeName: 'sentinel-node-01',
};
