function bufferToBase64Url(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  bytes.forEach((byte) => {
    binary += String.fromCharCode(byte);
  });
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function base64UrlToBuffer(value: string): ArrayBuffer {
  const padded = value.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(value.length / 4) * 4, '=');
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}

export function prepareRegistrationOptions(
  options: Record<string, any>
): PublicKeyCredentialCreationOptions {
  return {
    ...options,
    challenge: base64UrlToBuffer(options.challenge),
    user: {
      ...options.user,
      id: base64UrlToBuffer(options.user.id),
    },
    excludeCredentials: (options.excludeCredentials || []).map((credential: any) => ({
      ...credential,
      id: base64UrlToBuffer(credential.id),
    })),
  } as PublicKeyCredentialCreationOptions;
}

export function prepareAuthenticationOptions(
  options: Record<string, any>
): PublicKeyCredentialRequestOptions {
  return {
    ...options,
    challenge: base64UrlToBuffer(options.challenge),
    allowCredentials: (options.allowCredentials || []).map((credential: any) => ({
      ...credential,
      id: base64UrlToBuffer(credential.id),
    })),
  } as PublicKeyCredentialRequestOptions;
}

export function serializeCredential(credential: Credential) {
  const publicKeyCredential = credential as PublicKeyCredential;
  const response = publicKeyCredential.response as AuthenticatorResponse;
  const clientDataJSON = bufferToBase64Url(response.clientDataJSON);

  if (response instanceof AuthenticatorAttestationResponse) {
    return {
      id: publicKeyCredential.id,
      rawId: bufferToBase64Url(publicKeyCredential.rawId),
      response: {
        attestationObject: bufferToBase64Url(response.attestationObject),
        clientDataJSON,
      },
      type: publicKeyCredential.type,
    };
  }

  const authResponse = response as AuthenticatorAssertionResponse;
  return {
    id: publicKeyCredential.id,
    rawId: bufferToBase64Url(publicKeyCredential.rawId),
    response: {
      authenticatorData: bufferToBase64Url(authResponse.authenticatorData),
      clientDataJSON,
      signature: bufferToBase64Url(authResponse.signature),
      userHandle: authResponse.userHandle ? bufferToBase64Url(authResponse.userHandle) : null,
    },
    type: publicKeyCredential.type,
  };
}
