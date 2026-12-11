import { useState, useEffect, useCallback } from "react";
import { useMsal } from "@azure/msal-react";
import { InteractionRequiredAuthError } from "@azure/msal-browser";
import { loginRequest } from "../lib/msalConfig";

export const useAuth = () => {
  const { instance, accounts } = useMsal();
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);

  const user = accounts[0] ?? null;

  const login = async () => {
    setLoading(true);
    setAuthError(null);
    try {
      const result = await instance.loginPopup(loginRequest);
      instance.setActiveAccount(result.account);
      setAccessToken(result.accessToken);
    } catch (err) {
      console.error("Login failed:", err);
      setAuthError("Sign-in didn't complete. Check that pop-ups are allowed and try again.");
    } finally {
      setLoading(false);
    }
  };

  const logout = () => {
    instance.logoutPopup({ postLogoutRedirectUri: "/" });
    setAccessToken(null);
  };

  /**
   * Returns a valid access token, silently refreshing it when it has expired.
   * MSAL serves cached tokens until they're close to expiry, so this is cheap.
   */
  const getToken = useCallback(async (): Promise<string | null> => {
    const account = instance.getActiveAccount() ?? accounts[0];
    if (!account) return null;
    try {
      const res = await instance.acquireTokenSilent({ ...loginRequest, account });
      setAccessToken(res.accessToken);
      return res.accessToken;
    } catch (err) {
      if (err instanceof InteractionRequiredAuthError) {
        const res = await instance.acquireTokenPopup({ ...loginRequest, account });
        setAccessToken(res.accessToken);
        return res.accessToken;
      }
      throw err;
    }
  }, [instance, accounts]);

  // Restore an existing session on page load. If it can't be restored silently,
  // fall back to the sign-in screen (opening a popup here would be blocked).
  useEffect(() => {
    if (accounts.length === 0) return;
    instance
      .acquireTokenSilent({ ...loginRequest, account: accounts[0] })
      .then((res) => setAccessToken(res.accessToken))
      .catch(() => setAccessToken(null));
  }, [accounts, instance]);

  return {
    user,
    getToken,
    login,
    logout,
    loading,
    authError,
    isAuthenticated: !!user && !!accessToken,
  };
};
