package ai.penguincoach.membersecurity.member;

import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Answers, per request, whether a token's user is a member account that has been disabled. */
@Component
public class DisabledMembers {
    private final LegalMemberRepository members;

    public DisabledMembers(LegalMemberRepository members) {
        this.members = members;
    }

    @Transactional(readOnly = true)
    public boolean isDisabled(String username) {
        return members.findByUsername(username).map(member -> !member.isEnabled()).orElse(false);
    }
}
