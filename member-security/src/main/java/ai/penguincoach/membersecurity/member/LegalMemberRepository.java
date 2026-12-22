package ai.penguincoach.membersecurity.member;

import jakarta.persistence.LockModeType;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;

public interface LegalMemberRepository extends JpaRepository<LegalMember, Long> {
    Optional<LegalMember> findByUsername(String username);

    boolean existsByUsername(String username);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    Optional<LegalMember> findForUpdateByUsername(String username);
}
