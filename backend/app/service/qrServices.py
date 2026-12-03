from fastapi import HTTPException
from datetime import datetime, timezone
from app.core.supabase_user import get_user_supabase_client

class QrService:
    @staticmethod
    async def update_claim_qr(claim_id: str, actor: dict, qr_token: str, expires_at: str):
        try:
            supabase = actor["supabase"]
            auth_type = actor["auth_type"]
            actor_id = actor["actor_id"]

            claim_res = (
                supabase.table("claims")
                .select("*, items(user_id, guest_id)")
                .eq("id", claim_id)
                .execute()
            )

            if not claim_res.data:
                raise HTTPException(status_code=404, detail="Claim not found")
            claim = claim_res.data[0]

            # only the claimant generate the qr
            is_claimant = (
                claim.get("claimant_guest_id") == actor_id
                if auth_type == "guest"
                else claim.get("claimant_user_id") == actor_id
            )
            if not is_claimant:
                raise HTTPException(status_code=403, detail="You are not authorized to generate QR for this claim")

            if claim.get("status") != "approved":
                raise HTTPException(status_code=400, detail="Claim is not approved yet")
            
            updated = (
                supabase.table("claims")
                .update(
                    {
                        "current_qr_token": qr_token,
                        "qr_expires_at": expires_at
                    }
                )
                .eq("id", claim_id)
                .execute()
            )
            if not updated.data:
                raise HTTPException(status_code=500, detail="Failed to update claim with QR code")
            return updated.data[0]
        except HTTPException:
            raise
        except Exception as e:
            print(f"Error updating claim QR for claim {claim_id}: {str(e)}")
            raise HTTPException(status_code=500, detail=f"An error occurred while updating claim QR: {str(e)}")
