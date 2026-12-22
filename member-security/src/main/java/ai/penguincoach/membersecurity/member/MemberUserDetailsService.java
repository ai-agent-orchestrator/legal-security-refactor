package ai.penguincoach.membersecurity.member;

import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.core.userdetails.UsernameNotFoundException;

public class MemberUserDetailsService implements UserDetailsService {
    private final LegalMemberRepository members;

    public MemberUserDetailsService(LegalMemberRepository members) {
        this.members = members;
    }

    @Override
    public UserDetails loadUserByUsername(String username) {
        return members.findByUsername(username)
                .map(member -> User.withUsername(member.getUsername())
                        .password(member.getPasswordHash())
                        .roles(member.getRole().name())
                        .disabled(!member.isEnabled())
                        .build())
                .orElseThrow(() -> new UsernameNotFoundException("User not found"));
    }
}
