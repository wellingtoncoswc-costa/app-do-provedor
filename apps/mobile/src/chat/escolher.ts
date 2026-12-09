/** Seletores do sistema (foto da galeria, câmera, PDF). Só o que é nativo; a validação está em anexos.ts. */
import * as DocumentPicker from 'expo-document-picker';
import * as ImagePicker from 'expo-image-picker';

import { type ResultadoEscolha, montarArquivoLocal } from './anexos';

export type Escolha = ResultadoEscolha | null; // null = o usuário cancelou

// `Compatible` faz o iOS entregar JPEG em vez de HEIC (o servidor só aceita JPEG, PNG, WebP e PDF).
const OPCOES_FOTO = {
  mediaTypes: ['images'] as ImagePicker.MediaType[],
  quality: 0.8,
  preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
};

export async function escolherFoto(): Promise<Escolha> {
  const r = await ImagePicker.launchImageLibraryAsync(OPCOES_FOTO);
  return r.canceled || !r.assets[0] ? null : montarArquivoLocal(r.assets[0]);
}

export async function tirarFoto(): Promise<Escolha> {
  const p = await ImagePicker.requestCameraPermissionsAsync();
  if (!p.granted) return { ok: false, mensagem: 'Permita o uso da câmera nas configurações do celular para tirar fotos.' };
  const r = await ImagePicker.launchCameraAsync(OPCOES_FOTO);
  return r.canceled || !r.assets[0] ? null : montarArquivoLocal(r.assets[0]);
}

export async function escolherPdf(): Promise<Escolha> {
  const r = await DocumentPicker.getDocumentAsync({ type: 'application/pdf', copyToCacheDirectory: true });
  return r.canceled || !r.assets[0] ? null : montarArquivoLocal(r.assets[0]);
}
