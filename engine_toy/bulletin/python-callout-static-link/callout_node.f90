module callout_node
  use, intrinsic :: iso_c_binding
  implicit none
contains

  pure integer(c_int64_t) function turing_python_bit_length(value)
    integer(c_int64_t), intent(in), value :: value
    integer(c_int64_t) :: magnitude
    if (value == 0_c_int64_t) then
      turing_python_bit_length = 0_c_int64_t
    else if (value == -huge(value) - 1_c_int64_t) then
      turing_python_bit_length = bit_size(value)
    else
      magnitude = abs(value)
      turing_python_bit_length = bit_size(magnitude) - leadz(magnitude)
    end if
  end function turing_python_bit_length

  subroutine callout_node__root(t1) bind(C, name="callout_node__root")
    use, intrinsic :: iso_c_binding
    implicit none
    interface
      subroutine turing_external_reference_2f28209685454307f085(a0) bind(C, name="turing_external_reference_2f28209685454307f085")
        use, intrinsic :: iso_c_binding
        real(c_double) :: a0
      end subroutine turing_external_reference_2f28209685454307f085
    end interface
    integer(c_int64_t), intent(out) :: t1
    real(c_double) :: t0

    ! block entry
    t1 = 1_c_int64_t
    call turing_external_reference_2f28209685454307f085(t0)
    return
  end subroutine callout_node__root

end module callout_node
