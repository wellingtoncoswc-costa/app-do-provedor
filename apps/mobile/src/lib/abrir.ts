import { File } from 'expo-file-system';
import * as Sharing from 'expo-sharing';

/** Abre um arquivo local no visualizador do sistema; se não houver, oferece o compartilhar. */
export async function abrirArquivo(uri: string, mime: string | null): Promise<void> {
  try {
    await File.preview(new File(uri));
  } catch {
    if (await Sharing.isAvailableAsync()) await Sharing.shareAsync(uri, { mimeType: mime ?? undefined });
  }
}
